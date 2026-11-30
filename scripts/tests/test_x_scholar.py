import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.parse
import urllib.error

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from refresh_x_scholar import refresh
from update_x_scholar import make_post, collect_snapshot, fetch, metrics
from update_x_scholar_people import collect_events
from x_scholar_interactions import aggregate, interaction, outgoing_from_status
from x_scholar_x_api import authorization, collect_likes

OWNER = 'owner'
ALICE = {'screen_name': 'Alice', 'name': 'Alice Example'}


class InteractionsTest(unittest.TestCase):
    def test_directions_deduplication_and_self_exclusion(self):
        outgoing = {'id': '200', 'author': {'screen_name': OWNER},
                    'quote': {'id': '100', 'author': ALICE}}
        events = outgoing_from_status(outgoing, OWNER)
        events.extend(events[:])
        events.append(interaction(ALICE, OWNER, 'likes', 'outgoing', '100', '100'))
        events.append(interaction(ALICE, OWNER, 'replies', 'incoming', '300', '400'))
        events.append(interaction({'screen_name': OWNER}, OWNER, 'likes', 'incoming', '300', '300'))
        events.append(interaction({**ALICE, 'protected': True}, OWNER, 'likes', 'incoming', '300', '300'))
        people = aggregate(events)
        self.assertEqual(len(people), 1)
        self.assertEqual((people[0]['incoming'], people[0]['outgoing'], people[0]['interaction_count']), (1, 2, 3))
        self.assertEqual(people[0]['post_count'], 2)

    def test_outgoing_reposts_need_owner_evidence(self):
        raw = {'id': '100', 'author': ALICE, 'reposted_by': {'screen_name': OWNER}}
        self.assertEqual(outgoing_from_status(raw, OWNER)[0]['evidence']['direction'], 'outgoing')
        raw['reposted_by']['screen_name'] = 'someone_else'
        self.assertEqual(outgoing_from_status(raw, OWNER), [])

    def test_direct_replies_only_and_owner_replies_are_outgoing(self):
        replies = [{'id': '200', 'author': ALICE, 'replying_to': {'screen_name': OWNER, 'status': '100'}},
                   {'id': '201', 'author': {'screen_name': OWNER}, 'replying_to': {'screen_name': 'Alice', 'status': '200'}},
                   {'id': '202', 'author': ALICE, 'replying_to': {'screen_name': 'other', 'status': '500'}}]
        events = collect_events([{'kind': 'replies', 'post_id': '100', 'entries': replies}], OWNER)
        person = aggregate(events)[0]
        self.assertEqual((person['incoming'], person['outgoing']), (1, 1))
        self.assertEqual(person['name'], 'Alice Example')

    def test_post_index_excludes_own_replies_and_unattributed_other_posts(self):
        self.assertIsNone(make_post({'author': ALICE}, OWNER))
        self.assertIsNone(make_post({'author': {'screen_name': OWNER}, 'replying_to': ALICE}, OWNER))

    def test_plain_repost_excluded_but_own_quote_included(self):
        raw = {'id': '300', 'author': ALICE, 'reposted_by': {'screen_name': OWNER},
               'text': 'A shared post', 'created_timestamp': 1796000000, 'likes': 50}
        self.assertIsNone(make_post(raw, OWNER))
        quote = {**raw, 'author': {'screen_name': OWNER}, 'reposted_by': None,
                 'text': 'My commentary', 'quote': {'id': '200', 'author': ALICE}}
        post = make_post(quote, OWNER)
        self.assertEqual(post['kind'], 'quote')
        self.assertEqual(post['url'], 'https://x.com/owner/status/300')
        self.assertEqual(post['text'], 'My commentary')
        self.assertEqual(metrics([post])['likes'], 50)

    def test_missing_parent_is_not_fabricated(self):
        self.assertEqual(outgoing_from_status({'id': '200', 'author': {'screen_name': OWNER},
                         'replying_to': {'screen_name': 'Alice'}}, OWNER), [])


class LikesTest(unittest.TestCase):
    def test_oauth_signature_matches_published_oauth_example(self):
        header = authorization('http://photos.example.net/photos?file=vacation.jpg&size=original',
                               ('dpf43f3p2l4k3l03', 'kd94hf93k423kf44', 'nnch734d00sl2jdk', 'pfkkdhi9sl3r4s00'),
                               nonce='kllo9940pd9333jh', timestamp=1191242096)
        self.assertIn('oauth_signature="' + urllib.parse.quote('tR3+Ty81lMeYAr/Fid0kMTYa/WM=', safe='') + '"', header)

    def test_no_credentials_never_fabricates_zero_likes(self):
        with patch.dict('os.environ', {}, clear=True):
            events, coverage = collect_likes(OWNER, [])
        self.assertEqual(events, [])
        self.assertEqual(coverage['status'], 'not_connected')
        self.assertFalse(coverage['incoming_available'])

    @patch('x_scholar_x_api.time.sleep')
    def test_authenticated_likes_in_both_directions(self, _sleep):
        class Client:
            def get(self, path, query=None):
                if path == '/users/me':
                    return {'data': {'id': '1', 'username': OWNER}}
                if path == '/users/1/liked_tweets':
                    return {'data': [{'id': '100', 'author_id': '2'}],
                            'includes': {'users': [{'id': '2', 'username': 'Alice', 'name': 'Alice Example'}]}}
                if path == '/tweets/300/liking_users':
                    return {'data': [{'id': '2', 'username': 'Alice', 'name': 'Alice Example'}]}
                raise AssertionError(path)
        events, coverage = collect_likes(OWNER, [{'id': '300', 'likes': 1}], client=Client())
        self.assertEqual(coverage['status'], 'available')
        person = aggregate(events)[0]
        self.assertEqual((person['incoming'], person['outgoing'], person['likes']), (1, 1, 2))

    def test_wrong_authenticated_account_is_rejected(self):
        class Client:
            def get(self, path, query=None):
                return {'data': {'id': '2', 'username': 'someone_else'}}
        events, coverage = collect_likes(OWNER, [], client=Client())
        self.assertFalse(events)
        self.assertEqual(coverage['status'], 'authentication_failed')


class RefreshTest(unittest.TestCase):
    def test_sidebar_failure_publishes_posts_and_preserves_sidebar(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '_data').mkdir()
            for name in ['x_scholar.json', 'x_scholar_people.json']:
                (root / '_data' / name).write_text('previous snapshot')
            def run(command, check, timeout):
                if 'update_x_scholar_people.py' in command[1]:
                    raise subprocess.CalledProcessError(1, command)
                Path(command[-1]).write_text(json.dumps({'handle': OWNER, 'posts': [{'id': '1'}]}))
            refresh(root=root, run=run)
            self.assertEqual(json.loads((root / '_data/x_scholar.json').read_text())['posts'][0]['id'], '1')
            self.assertEqual((root / '_data/x_scholar_people.json').read_text(), 'previous snapshot')
            health = json.loads((root / '_data/x_scholar_refresh.json').read_text())
            self.assertEqual((health['posts'], health['people']), ('ok', 'failed'))

    def test_success_promotes_both_snapshots(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '_data').mkdir()
            def run(command, check, timeout):
                key = 'people' if 'update_x_scholar_people.py' in command[1] else 'posts'
                Path(command[-1]).write_text(json.dumps({'handle': OWNER, key: [{'id': '1'}]}))
            refresh(root=root, run=run)
            self.assertEqual(json.loads((root / '_data/x_scholar_people.json').read_text())['handle'], OWNER)



class TimelineTest(unittest.TestCase):
    def raw(self, post_id):
        return {'id': post_id, 'author': {'screen_name': OWNER},
                'text': 'A post', 'created_timestamp': 1796000000, 'likes': 3}

    @patch('update_x_scholar.time.sleep')
    def test_old_page_failure_keeps_new_and_cached_posts(self, _sleep):
        old = make_post(self.raw('100'), OWNER)
        previous = {'handle': OWNER, 'updated_at': '2026-11-26T00:00:00Z', 'posts': [old]}
        with tempfile.TemporaryDirectory() as directory, patch('update_x_scholar.fetch', side_effect=[
            {'user': {'name': OWNER}},
            {'results': [self.raw('200')], 'cursor': {'bottom': 'older'}},
            urllib.error.HTTPError('url', 404, 'Not found', {}, None),
            {'tweet': self.raw('200')},
        ]):
            result = collect_snapshot(OWNER, previous=previous, root=Path(directory))
        self.assertEqual({p['id'] for p in result['posts']}, {'100', '200'})
        self.assertEqual(result['refresh']['new_posts'], 1)
        self.assertEqual(result['refresh']['retained_posts'], 1)
        self.assertEqual(result['refresh']['status'], 'partial')
        self.assertFalse(result['timeline_exhausted'])
        cached = next(p for p in result['posts'] if p['id'] == '100')
        self.assertEqual(cached['refreshed_at'], previous['updated_at'])

    def test_individual_status_catches_missing_reply_metadata(self):
        previous = {'handle': OWNER, 'posts': [make_post(self.raw('100'), OWNER)]}
        with tempfile.TemporaryDirectory() as directory, patch('update_x_scholar.fetch', side_effect=[
            {'user': {'name': OWNER}},
            {'results': [self.raw('100'), self.raw('200')]},
            {'tweet': {**self.raw('200'), 'replying_to': 'someone'}},
        ]):
            result = collect_snapshot(OWNER, previous=previous, root=Path(directory))
        self.assertEqual([p['id'] for p in result['posts']], ['100'])

    def test_reposts_removed_from_timeline_and_previous_archive(self):
        repost = {**self.raw('300'), 'author': ALICE, 'reposted_by': {'screen_name': OWNER}}
        previous = {'handle': OWNER, 'posts': [
            {**make_post(self.raw('300'), OWNER), 'kind': 'repost', 'author_handle': 'Alice'}]}
        with tempfile.TemporaryDirectory() as directory, patch('update_x_scholar.fetch', side_effect=[
            {'user': {'name': OWNER}}, {'results': [repost, self.raw('100')]},
            {'tweet': self.raw('100')}
        ]):
            result = collect_snapshot(OWNER, previous=previous, root=Path(directory))
        self.assertEqual([p['id'] for p in result['posts']], ['100'])
        self.assertEqual(result['metrics']['likes'], 3)

    def test_first_page_failure_does_not_claim_freshness(self):
        with patch('update_x_scholar.fetch', side_effect=[
            {'user': {'name': OWNER}}, RuntimeError('unavailable')
        ]), self.assertRaisesRegex(RuntimeError, 'Recent timeline unavailable'):
            collect_snapshot(OWNER)

    def test_empty_timeline_does_not_replace_archive(self):
        with patch('update_x_scholar.fetch', side_effect=[
            {'user': {'name': OWNER}}, {'results': []}
        ]), self.assertRaisesRegex(RuntimeError, 'No original posts returned'):
            collect_snapshot(OWNER)

    @patch('update_x_scholar.time.sleep')
    def test_repeated_cursor_preserves_archive_and_marks_partial(self, _sleep):
        with tempfile.TemporaryDirectory() as directory, patch('update_x_scholar.fetch', side_effect=[
            {'user': {'name': OWNER}},
            {'results': [self.raw('200')], 'cursor': {'bottom': 'same'}},
            {'results': [self.raw('200')], 'cursor': {'bottom': 'same'}},
            {'tweet': self.raw('200')},
        ]):
            result = collect_snapshot(OWNER, root=Path(directory))
        self.assertEqual(result['post_count'], 1)
        self.assertEqual(result['refresh']['status'], 'partial')
        self.assertIn('repeated cursor', result['refresh']['warnings'][0])

    @patch('update_x_scholar.time.sleep')
    def test_retry_transient_404(self, sleep):
        from io import StringIO
        with patch('update_x_scholar.urllib.request.urlopen', side_effect=[
            urllib.error.HTTPError('url', 404, 'Not found', {}, None),
            StringIO('{"code":200,"results":[]}')
        ]) as request:
            self.assertEqual(fetch('/test')['results'], [])
        self.assertEqual(request.call_count, 2)
        sleep.assert_called_once_with(1)

    def test_post_failure_preserves_snapshots_and_records_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '_data').mkdir()
            for name in ('x_scholar.json', 'x_scholar_people.json'):
                (root / '_data' / name).write_text('previous snapshot')
            def run(command, **kwargs):
                raise subprocess.CalledProcessError(1, command)
            with self.assertRaises(subprocess.CalledProcessError):
                refresh(root=root, run=run)
            for name in ('x_scholar.json', 'x_scholar_people.json'):
                self.assertEqual((root / '_data' / name).read_text(), 'previous snapshot')
            self.assertEqual(json.loads((root / '_data/x_scholar_refresh.json').read_text())['posts'], 'failed')

if __name__ == '__main__':
    unittest.main()

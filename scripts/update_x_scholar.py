#!/usr/bin/env python3
"""Refresh a static X Scholar snapshot from the public FxTwitter API."""
import argparse
import collections
import datetime as dt
import json
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from x_scholar_interactions import outgoing_from_status

ROOT = Path(__file__).resolve().parents[1]
API = 'https://api.fxtwitter.com'


def fetch(path, attempts=4):
    """Retry transient upstream failures, including FxEmbed's intermittent 404s."""
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(API + path, headers={
                'User-Agent': 'Sarthak-X-Scholar/2.0 (public profile snapshot)',
                'Accept': 'application/json',
            })
            with urllib.request.urlopen(request, timeout=20) as response:
                data = json.load(response)
            if data.get('code') != 200:
                raise RuntimeError(f'API returned {data.get("code")}: {data.get("message", path)}')
            return data
        except (urllib.error.URLError, TimeoutError, ValueError, RuntimeError) as error:
            if isinstance(error, urllib.error.HTTPError) and error.code not in (404, 408, 429, 500, 502, 503, 504):
                raise
            if attempt + 1 == attempts:
                raise
            print(f'Retrying public API request ({attempt + 1}/{attempts - 1}): {type(error).__name__}', flush=True)
            time.sleep(2 ** attempt)


def h_index(posts):
    likes = sorted((p['likes'] for p in posts if p['likes'] is not None), reverse=True)
    return max((rank for rank, count in enumerate(likes, 1) if count >= rank), default=0)


def metrics(posts):
    posts = [p for p in posts if p.get('kind') != 'repost']
    return {'likes': sum(p['likes'] or 0 for p in posts),
            'h_index': h_index(posts),
            'i10_index': sum(p['likes'] is not None and p['likes'] >= 10 for p in posts)}


def make_post(raw, handle):
    if raw.get('type', 'status') != 'status':
        return None
    author = raw.get('author') or {}
    author_handle = author.get('screen_name', '')
    reposted = (raw.get('reposted_by') or {}).get('screen_name', '').lower() == handle.lower()
    if author_handle.lower() != handle.lower() and not reposted:
        return None
    if not re.fullmatch(r'[A-Za-z0-9_]{1,15}', author_handle):
        return None
    if not reposted and (raw.get('replying_to') or raw.get('replying_to_status')):
        return None
    text = raw.get('text', '').strip()
    if not text or not re.fullmatch(r'\d+', str(raw.get('id', ''))):
        return None
    timestamp = raw.get('created_timestamp')
    if timestamp:
        date = dt.datetime.fromtimestamp(timestamp, dt.timezone.utc)
    else:
        date = dt.datetime.strptime(raw['created_at'], '%a %b %d %H:%M:%S %z %Y')
    # Remove standalone shortlinks from the displayed title; retain original text for search/export.
    title = re.sub(r'https?://\S+', '', text)
    title = re.sub(r'\s+', ' ', title).strip() or text
    if len(title) > 260:
        title = title[:257].rsplit(' ', 1)[0] + '…'
    likes = raw.get('likes')
    likes = likes if isinstance(likes, int) and likes >= 0 else None
    return {
        'id': str(raw['id']), 'url': f'https://x.com/{author_handle}/status/{raw["id"]}',
        'kind': 'repost' if reposted else 'post',
        'author_handle': author_handle, 'author_name': author.get('name') or author_handle,
        'text': text, 'title': title, 'date': date.date().isoformat(), 'year': date.year,
        'likes': likes, 'reposts': raw.get('reposts', raw.get('retweets')),
        'replies': raw.get('replies'), 'views': raw.get('views'),
    }


def collect_snapshot(handle, max_pages=30, previous=None, root=ROOT):
    """Merge fresh pages into an archive; a broken older page must not hide new posts."""
    previous = previous or {}
    if previous and previous.get('handle', '').lower() != handle.lower():
        raise ValueError('Previous snapshot belongs to a different account.')
    now = dt.datetime.now(dt.timezone.utc)
    warnings = []
    posts = {post['id']: dict(post, refreshed_at=post.get('refreshed_at', previous.get('updated_at')))
             for post in previous.get('posts', [])}
    old_ids = set(posts)
    refreshed_ids = set()
    outgoing = {}
    for event in previous.get('outgoing_interactions', []):
        evidence = event['evidence']
        outgoing[(evidence['kind'], evidence['id'], evidence['post_id'])] = event
    # Profile metadata is optional: a profile outage should not block the timeline.
    try:
        profile = fetch('/' + handle)['user']
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, RuntimeError) as error:
        profile = {'name': previous.get('name', handle), 'followers': previous.get('followers')}
        warnings.append('Profile metadata unavailable: ' + type(error).__name__)
    cursor = None
    seen_cursors = set()
    complete = False
    for page in range(max_pages):
        # Fetch full activity and apply author/reply/repost filtering consistently here.
        query = {'count': 100, 'with_replies': 1}
        if cursor:
            query['cursor'] = cursor
        try:
            data = fetch('/2/profile/' + handle + '/statuses?' + urllib.parse.urlencode(query))
            results = data['results']
            if not isinstance(results, list):
                raise ValueError('Invalid timeline page')
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, RuntimeError) as error:
            if page == 0:
                raise RuntimeError('Recent timeline unavailable; previous posts left unchanged.') from error
            warnings.append(f'Timeline stopped at page {page + 1}: {type(error).__name__}')
            break
        for raw in results:
            for event in outgoing_from_status(raw, handle):
                evidence = event['evidence']
                outgoing[(evidence['kind'], evidence['id'], evidence['post_id'])] = event
            post = make_post(raw, handle)
            if post:
                post['refreshed_at'] = now.isoformat()
                posts[post['id']] = post
                refreshed_ids.add(post['id'])
        print(f'Page {page + 1}: {len(results)} timeline entries; {len(posts)} posts and reposts indexed.', flush=True)
        next_cursor = (data.get('cursor') or {}).get('bottom')
        if not results or not next_cursor:
            complete = True
            break
        if next_cursor == cursor or next_cursor in seen_cursors:
            warnings.append('Timeline returned a repeated cursor.')
            break
        seen_cursors.add(next_cursor)
        cursor = next_cursor
        time.sleep(0.25)
    if not refreshed_ids:
        raise RuntimeError('No original posts returned; existing snapshot left unchanged.')
    if not complete and not warnings:
        warnings.append('Timeline page limit reached; older posts retained.')
    # Activity pages sometimes omit reply metadata. Verify newly discovered posts
    # against their individual status before admitting them to the archive.
    for post_id in sorted(set(posts) - old_ids):
        if posts[post_id].get('kind') == 'repost':
            continue  # Repost ownership is evidenced by the timeline, not the original status.
        try:
            post = make_post(fetch('/' + handle + '/status/' + post_id)['tweet'], handle)
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, RuntimeError) as error:
            post = None
            warnings.append(f'New post {post_id} could not be verified: {type(error).__name__}')
        if post:
            posts[post_id] = dict(post, refreshed_at=now.isoformat())
        else:
            posts.pop(post_id)
            refreshed_ids.discard(post_id)
    if not refreshed_ids:
        raise RuntimeError('No verified original posts returned; existing snapshot left unchanged.')
    # The timeline can omit pinned posts; explicitly included IDs survive refreshes.
    known_ids = set()
    required_ids = set()
    include_path = root / '_data' / 'x_scholar_includes.json'
    if include_path.exists():
        includes = json.loads(include_path.read_text())
        required_ids.update(str(post_id) for post_id in includes.get('post_ids', [])
                            if re.fullmatch(r'\d+', str(post_id)))
        known_ids.update(required_ids)
    # Also include older public posts already linked from this website.
    for path in [root / 'index.md', *sorted((root / '_pages').glob('*.md'))]:
        if not path.exists():
            continue
        known_ids.update(re.findall(r'(?:x\.com|twitter\.com)/' + re.escape(handle) + r'/status/(\d+)', path.read_text()))
    for post_id in sorted(known_ids - refreshed_ids):
        try:
            raw = fetch('/' + handle + '/status/' + post_id)['tweet']
            post = make_post(raw, handle)
            if post:
                post['refreshed_at'] = now.isoformat()
                posts[post['id']] = post
                refreshed_ids.add(post['id'])
            elif post_id in required_ids:
                raise RuntimeError(f'Included post {post_id} is not an original post by @{handle}.')
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, RuntimeError) as error:
            if post_id in required_ids and post_id not in posts:
                raise RuntimeError(f'Could not refresh required post {post_id}; existing snapshot left unchanged.') from error
            warnings.append(f'Post {post_id} could not be refreshed: {type(error).__name__}')
    since_year = now.year - 5
    ordered = sorted(posts.values(), key=lambda p: (p['likes'] if p['likes'] is not None else -1, p['id']), reverse=True)
    yearly = collections.defaultdict(int)
    for post in ordered:
        yearly[post['year']] += 0 if post.get('kind') == 'repost' else (post['likes'] or 0)
    max_likes = max(yearly.values(), default=1) or 1
    years = [{'year': year, 'likes': count, 'height': round(count / max_likes * 100, 2)}
             for year, count in sorted(yearly.items())]
    snapshot = {
        'handle': handle, 'name': profile['name'], 'profile_url': f'https://x.com/{handle}',
        'followers': profile.get('followers'), 'updated_at': now.isoformat(),
        'updated_date': now.date().isoformat(), 'since_year': since_year,
        'source': API, 'timeline_exhausted': complete,
        'scope': 'Original posts, quote posts, and evidenced reposts. Own replies excluded; metrics exclude reposts. Previously indexed posts are retained with their last-known engagement.',
        'refresh': {'status': 'partial' if warnings or not complete else 'ok',
                    'new_posts': len(set(posts) - old_ids), 'refreshed_posts': len(refreshed_ids),
                    'retained_posts': len(set(posts) - refreshed_ids), 'warnings': warnings},
        'post_count': len(ordered), 'metrics': metrics(ordered),
        'recent_metrics': metrics([p for p in ordered if p['year'] >= since_year]),
        'years': years, 'posts': ordered,
        'outgoing_interactions': [outgoing[key] for key in sorted(outgoing)],
    }
    return snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--handle', default='sarthak__bhagat')
    parser.add_argument('--max-pages', type=int, default=30)
    parser.add_argument('--previous', type=Path, default=ROOT / '_data' / 'x_scholar.json')
    parser.add_argument('--output', type=Path, default=ROOT / '_data' / 'x_scholar.json')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_]{1,15}', args.handle) or args.max_pages < 1:
        parser.error('Use a valid X handle and a positive page limit.')
    previous = json.loads(args.previous.read_text()) if args.previous.exists() else {}
    snapshot = collect_snapshot(args.handle, args.max_pages, previous)
    # Replace atomically only after recent posts have been successfully fetched.
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix('.tmp')
    temporary.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(args.output)
    print(f'Saved {snapshot["post_count"]} posts to {args.output}; {snapshot["refresh"]}.', flush=True)


if __name__ == '__main__':
    main()

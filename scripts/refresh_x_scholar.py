#!/usr/bin/env python3
"""Publish fresh posts independently of the optional interactions sidebar."""
import datetime as dt
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def publish(destination, data):
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    temporary.replace(destination)


def refresh(root=ROOT, run=subprocess.run):
    health = {'attempted_at': dt.datetime.now(dt.timezone.utc).isoformat(),
              'posts': 'failed', 'people': 'not_attempted'}
    try:
        with tempfile.TemporaryDirectory(prefix='x-scholar-') as directory:
            staged = Path(directory)
            posts, people = staged / 'posts.json', staged / 'people.json'
            run([sys.executable, str(root / 'scripts/update_x_scholar.py'),
                 '--previous', str(root / '_data/x_scholar.json'),
                 '--output', str(posts)], check=True, timeout=600)
            post_data = json.loads(posts.read_text())
            if not post_data.get('posts'):
                raise RuntimeError('Empty post refresh; previous posts retained.')
            publish(root / '_data/x_scholar.json', post_data)
            health['posts'] = post_data.get('refresh', {}).get('status', 'ok')
            try:
                run([sys.executable, str(root / 'scripts/update_x_scholar_people.py'),
                     '--snapshot', str(posts), '--output', str(people)], check=True, timeout=480)
                people_data = json.loads(people.read_text())
                if not people_data.get('people') or people_data['handle'] != post_data['handle']:
                    raise RuntimeError('Invalid sidebar snapshot; previous sidebar retained.')
                publish(root / '_data/x_scholar_people.json', people_data)
                health['people'] = 'ok'
            except (subprocess.SubprocessError, OSError, ValueError, KeyError, RuntimeError) as error:
                health['people'] = 'failed'
                print(f'Posts saved; previous sidebar retained: {error}', flush=True)
    finally:
        publish(root / '_data/x_scholar_refresh.json', health)
    print(f'X Scholar refresh: {health}', flush=True)


if __name__ == '__main__':
    refresh()

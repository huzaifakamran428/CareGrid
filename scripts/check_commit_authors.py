"""Read-only GitHub Actions report. Never print commit emails or untrusted messages."""
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen


def commits(payload, fetch):
    if 'pull_request' in payload:
        pr = payload['pull_request']
        before, after = pr['base']['sha'], pr['head']['sha']
    else:
        before, after = payload['before'], payload['after']
        if before == '0' * 40:
            # For a new branch check the initial push, not all shared ancestors.
            pushed = payload.get('commits') or [{'id': after}]
            if len(pushed) >= 2048:
                raise RuntimeError('Initial push too large to verify. Check the pull request.')
            for item in pushed:
                yield fetch('commits/' + item['id'])
            return
    page, seen = 1, 0
    while True:
        result = fetch(f'compare/{before}...{after}?per_page=100&page={page}')
        rows = result['commits']
        yield from rows
        seen += len(rows)
        if seen >= result['total_commits']:
            break
        if not rows:
            raise RuntimeError('GitHub returned an incomplete comparison.')
        page += 1


def issue(row):
    author = row['commit']['author']
    name = (author.get('name') or '').strip().casefold()
    email = (author.get('email') or '').strip().casefold()
    if (name in {'', 'your name', 'yourname', 'your full name', 'username'} or
            email.split('@')[-1] in {'example.com', 'example.org', 'example.net'}):
        return 'Placeholder identity'
    if not (row.get('author') or {}).get('login'):
        return 'Email not linked to GitHub'
    return ''


def main():
    env = os.environ
    root = env['GITHUB_API_URL'] + '/repos/' + env['GITHUB_REPOSITORY'] + '/'
    event = json.loads(Path(env['GITHUB_EVENT_PATH']).read_text())
    actor = event['sender']['login']
    role = 'PR event by' if 'pull_request' in event else 'Pushed by'

    def fetch(path):
        req = Request(root + path, headers={'Authorization': 'Bearer ' + env['GH_TOKEN']})
        with urlopen(req, timeout=25) as response:
            return json.load(response)

    errors = 0
    report = [f'## {role} @{actor}', '', 'Commit | GitHub author | Result', '--- | --- | ---']
    for row in commits(event, fetch):
        login = (row.get('author') or {}).get('login')
        error = issue(row)
        sha = row['sha'][:10]
        if error:
            errors += 1
            print(f'::error::{sha} {error}. See CONTRIBUTING.md.')
        elif login != actor and 'pull_request' not in event and len(row['parents']) < 2:
            print(f'::notice::{sha} authored by @{login}, pushed by @{actor}. Check if intentional.')
        report.append(f"{sha} | {('@' + login) if login else 'Unlinked'} | {error or 'Linked'}")
    Path(env['GITHUB_STEP_SUMMARY']).write_text('\n'.join(report) + '\n')
    if errors:
        raise SystemExit(f'{errors} commit(s) need attribution review. See CONTRIBUTING.md.')


if __name__ == '__main__':
    main()

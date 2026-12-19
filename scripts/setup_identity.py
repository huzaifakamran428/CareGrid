"""Set identity only for this clone, using the developer's own GitHub CLI session."""
import json
import subprocess
from pathlib import Path


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def main():
    if Path(output('git', 'rev-parse', '--show-toplevel')).resolve() != Path(__file__).resolve().parents[1]:
        raise SystemExit('Run this from your own CareGrid checkout.')
    profile = json.loads(output('gh', 'api', '--hostname', 'github.com', 'user'))
    login = profile['login']
    print(f'GitHub CLI is signed in as @{login}. If this is not you, stop and run gh auth switch.')
    if input('Confirm by typing your own GitHub username: ').strip() != login:
        raise SystemExit('No changes made.')
    name = input('Your commit display name (Enter to use your username): ').strip() or login
    if name.casefold() in {'your name', 'yourname', 'username', 'your full name'} or any(c in name for c in '<>'):
        raise SystemExit('Enter your own name or username.')
    email = f"{profile['id']}+{login}@users.noreply.github.com"
    for key, value in [('user.name', name), ('user.email', email), ('user.useConfigOnly', 'true')]:
        subprocess.run(['git', 'config', '--local', key, value], check=True)
    if f'<{email}>' not in output('git', 'var', 'GIT_AUTHOR_IDENT'):
        raise SystemExit('Another setting overrides this email. Check GIT_AUTHOR_EMAIL.')
    print(f'Configured future local commits for @{login}. Check your push account separately.')


if __name__ == '__main__':
    main()

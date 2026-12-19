# GitHub credit for CareGrid

## Set up each developer's own clone

Sign in to GitHub with your own account. Use a separate OS profile or clone on shared computers. In the repository root, run these commands with GitHub CLI and Python 3 installed.

```sh
gh auth login --hostname github.com
gh auth status
python scripts/setup_identity.py
git var GIT_AUTHOR_IDENT
git remote -v
```

Check that the account shown is yours. The script asks you to confirm it and sets this repository's author name and GitHub noreply email only. Without GitHub CLI, use `git config --local user.name` and `git config --local user.email` with your own values copied from [GitHub Emails](https://github.com/settings/emails). Verify the resulting author before committing. Keep personal email addresses out of screenshots.

## Preserve authorship through release

1. Pull the relevant existing feature branch using `git pull --ff-only`. Commit your own staged work. Check `git log -1 --format="%h %an <%ae>"` locally.
2. Push the branch from your personal login. HTTPS credentials, SSH keys, IDEs and connected coding assistants can use different accounts. Check the active account in the tool doing the push. A shared login produces activity under its owner.
3. Check the branch in [Activity](https://github.com/huzaifakamran428/CareGrid/activity) and the commit page. One push can carry many commits. A maintainer can push another developer's commits without changing their authors.
4. Open the feature PR into develop. Use **Create a merge commit** there and from develop to main. Keep individual commits. Use [co-author trailers](https://docs.github.com/en/pull-requests/committing-changes-to-your-project/creating-and-editing-commits/creating-a-commit-with-multiple-authors) only for real joint work and with agreed addresses.

## Fixing previous mistakes

- For an unlinked commit, its author can add and verify the original email they own in GitHub settings. Recheck after GitHub updates the graph. Never claim another person's address.
- For placeholder or incorrect email on published commits, document the correction in a reviewed PR with the original author's confirmation. Do not rewrite shared history or invent credit. For an unpublished last commit only, fix the identity and run `git commit --amend --reset-author --no-edit` with a clean index.
- The [contributors graph](https://github.com/huzaifakamran428/CareGrid/graphs/contributors) uses main. Feature-only work will not appear there until integrated. Activity is a separate log of authenticated operations.

The attribution check flags missing account links and placeholders. It reports the event actor separately. It cannot establish who physically wrote code or change past push events. An administrator can require the authors check in rules for develop and main. A failed push check runs after the push.

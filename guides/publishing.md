# Publish only the reusable repository

The clean repository contains code, skills, guidance and fictional examples. Personal career/, config/, docs/, data/, applications/, credentials and generated files are ignored. Never upload a parent workspace or force-add ignored files.

Before the first public release, confirm redistribution rights for the existing code and choose a license. See NOTICE.md. Publishing without a license does not grant others normal open-source reuse rights.

Create an empty repository on GitHub, then run from this repository root:

```sh
git init -b main
uv run python scripts/check_public.py
git add .
uv run python scripts/check_public.py
git diff --cached --stat
git diff --cached
# Verify your intended author and committer before committing.
git var GIT_AUTHOR_IDENT
git var GIT_COMMITTER_IDENT
git commit -m "Add reusable job application workspace"
git remote add origin YOUR_GITHUB_REPOSITORY_URL
git push -u origin main
```

The checker inspects tracked and unignored files and staged blobs. It blocks private workspace directories, binaries, suspicious credentials, local home paths and non-example email addresses. It is a heuristic, not proof that arbitrary future prose is anonymous. Review names, companies, chronology, URLs, metadata and screenshots manually. Never rely on .gitignore to remove files already committed; it does not erase history.

The initial export intentionally has no inherited Git history. Future leaks need history cleanup and credential rotation where applicable. Keep ongoing personal data out of public issues, pull requests and screenshots too.

CI runs offline tests, lint and the privacy check. It does not validate live job boards, mailbox delivery or third-party application forms.

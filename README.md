# Fieldwork

A local job-search workspace for you and your AI: find roles, make evidence-backed CVs, track applications and replies, and prepare for interviews. Includes a browser dashboard, a Python CLI and eight portable AI skills.

**Your data stays in ignored local folders. The repository contains fictional examples only.** It is built primarily for software, AI and ML roles; other careers need adapted summaries, role terms and interview prompts. This is an assisted workflow, not an unattended universal application bot.

## Start in five minutes

You need Git and [uv](https://docs.astral.sh/uv/getting-started/installation/). Python 3.11+ is required; uv can provision Python. Clone or download this repository, open a terminal in its root, then run:

```sh
uv sync --locked
uv run python -m jobsearch init
uv run python -m jobsearch doctor
uv run python -m jobsearch serve
```

Open [localhost:8765](http://127.0.0.1:8765). Stop with Ctrl-C. No paid API key or LaTeX installation is required. Use one server process. Do not expose the server to the internet or a shared network.

Init copies fictional starter files into career/, config/ and docs/. Running it again preserves existing files. An empty board is expected: there are no enabled discovery sources by default.

## Give your AI this prompt

> Read AGENTS.md and the job-orchestrate skill in .agents/skills/. Help me replace the fictional profile and claims with my confirmed facts and source documents, configure my target locations and excluded employers, and prepare one application for review. Ask about unknown facts when needed. Do not submit applications or send messages yet.

Works with Codex, Claude Code and other assistants that can read files and run commands. CLAUDE.md points to the same instructions. For an AI without local file tools, give it the relevant skill text and run the commands yourself. Browser interaction, PDF visual review and email require suitable tools/accounts or manual help; the CLI does not provide those accounts.

## Make it yours

1. Edit `career/profile.json`: your contacts, exact work history, education, four track summaries and unknown answers. All starter identities and achievements are fictional.
2. Replace `career/master-cv.md` with your complete chronology. Put private evidence in `docs/`.
3. Edit `career/claims.json`: each usable accomplishment needs an ID, role ID, truthful bullet, source path and exact quote. Only mark public-safe, verified claims usable. Read [setup and evidence](guides/setup.md).
4. Set `config/preferences.json`: cities, role terms, excluded employers/domains, timezone and optional remote_country. Language, eligibility and salary always need human/AI review.
5. Add observed board IDs to `config/sources.json`, or import a listing directly. See [commands](guides/commands.md).
6. Run init to reindex your documents, then doctor to find mismatched source quotes. Review generated CVs and letters before using them.

Keep personal changes in the local files, **not examples/**. Back up career/, config/, docs/, data/ and applications/ privately. Stop the server before copying the SQLite database.

## Try a safe demo

After init:

```sh
uv run python -m jobsearch import --file examples/job.json
uv run python -m jobsearch list
uv run python -m jobsearch prepare JOB_ID --track software
```

Replace JOB_ID with the ID printed by import/list. The demo listing is marked historical and cannot be submitted through the tracker. Open its generated PDF in applications/JOB_ID/VERSION/. Never use the fictional CV for a real job.

## Skills and workflow

| Skill | Purpose |
|---|---|
| job-orchestrate | Coordinate a bounded campaign |
| job-discover | Find, verify and import matching roles |
| create-cv | Select evidence, write and visually review a CV |
| job-tailor | Review a role-specific letter and answers |
| job-apply | Complete authorized forms and record receipts |
| job-outreach | Verify a contact and send authorized outreach |
| job-responses | Match replies to applications |
| job-interview | Prepare and rehearse using submitted evidence |

Each skill lives at `.agents/skills/NAME/SKILL.md`. Discovery supports Greenhouse, Lever and Ashby, plus structured URL and pasted-description import. Fit scores measure keyword overlap, not interview probability. Geography matching does not establish work authorization. LinkedIn is a manual/saved-search import source.

Preparation produces PDF, text, Markdown, HTML, a letter, answers and a private evidence report. Preserve versioned packages. Use edit-letter for revisions and --preview to compare a new CV without replacing an existing application. An actual browser confirmation is required to record submission. Email dispatch is separately authorized and recorded; ambiguous outcomes are never automatically retried.

## Optional email

Copy `.env.example` to `.env` and enter your own SMTP/IMAP credentials locally. Do not paste credentials into chat. Alternatively use your AI's connected email service and record its real receipt. [The command guide](guides/commands.md) covers both. IMAP sync follows tracked outreach threads; it is not a complete ATS inbox monitor.

## Repository layout

```text
jobsearch/          Python CLI, local server, dashboard and PDF generator
tests/              Offline tests using fictional isolated fixtures
.agents/skills/     Eight portable agent workflows
examples/           Fictional starter data and demo listing
guides/             Setup, commands, privacy and review guidance
scripts/            Pre-publication privacy check
career/, config/    Created by init; personal, ignored by Git
docs/               Private source evidence, ignored by Git
data/, applications/ Local tracker and generated packages, ignored by Git
```

## Develop or share

```sh
uv run pytest -q
uv run ruff check jobsearch tests scripts
uv run python scripts/check_public.py
```

Tests isolate candidate data and mock outbound boundaries. They do not apply to jobs or send mail. The privacy check examines both publishable working files and staged file contents; review its findings before committing. See [publishing](guides/publishing.md) for GitHub steps and limits, and [NOTICE.md](NOTICE.md) for code provenance. No license grant is included until redistribution rights and the desired license are confirmed.

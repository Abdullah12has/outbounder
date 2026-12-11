---
name: job-orchestrate
description: Coordinate a candidate-authorized job search using the shared tracker.
---

# job-orchestrate

Work from the repository root. Read `AGENTS.md` and the local candidate profile and preferences. Use the existing CLI and tracker; never create a parallel tracker.

Run `uv run python -m jobsearch doctor`. If local files are missing, follow README.md setup. Confirm the candidate has replaced all fictional examples. Read `guides/application-quality.md`.

Use the sibling skills in order: job-discover, create-cv, job-tailor, job-apply, job-outreach, job-responses and job-interview. Default to preparing at most five well-matched roles per batch. Before tailoring or applying, score every candidate job for interview likelihood: compare the master CV and evidence against the job description (`uv run python -m jobsearch list` shows `interview_score`; details are in each job's `fit.interview`). Work the queue from the highest score down. The score is the fit score minus penalties for requested years above the candidate's, senior titles under five years, required Finnish and security screening; it orders effort and is not a prediction. Review eligibility, essential requirements, language, salary and deadlines before committing effort. Unknown facts remain unanswered.

`uv run python -m jobsearch run --prepare 5` discovers and drafts packages. It does not submit forms or send emails. Inspect and improve every draft before use. Building or setting up this system does not authorize a live campaign. Use the user's actual scope and existing authorization; request missing authorization only for the operation that needs it.

Report discovered, prepared, confirmed submissions, sent messages, replies and interviews separately. Save real receipts. Track results after 14 and 28 days without treating pending applications as rejections. Schedules require a separate user request and the AI's supported scheduling tool; notify only on meaningful change.

---
name: job-tailor
description: Prepare and review an evidence-backed application package for a specific vacancy.
---

# job-tailor

Work from the repository root. Read `AGENTS.md` and the local candidate profile and preferences. Use the existing CLI and tracker; never create a parallel tracker.

Read the complete listing and use create-cv first. Run `uv run python -m jobsearch show JOB_ID` to inspect fit, listing hash and current package. Use `prepare` with the reviewed evidence selection and optional editorial brief.

Rewrite cover-letter.md to explain this role, one verified company-specific reason and supported achievements. Avoid unsupported claims about the candidate or employer. Save the reviewed text via `uv run python -m jobsearch edit-letter JOB_ID --file LETTER.md`; this versions the package and preserves the CV bytes. Do not edit immutable generated package files directly.

Check application-answers.json against confirmed facts. Null is unknown, not no. Review dates, titles, degree status, authorization, sponsorship and language without inferring them from location or education. Prepare custom answers only from candidate-confirmed sources. Review company history for an existing interview or offer.

Report readiness, missing material answers and exact package location. Submissions belong to job-apply; email belongs to job-outreach.

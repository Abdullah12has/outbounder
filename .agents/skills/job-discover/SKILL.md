---
name: job-discover
description: Discover and import openings matching the candidate’s configured role and location preferences.
---

# job-discover

Work from the repository root. Read `AGENTS.md` and the local candidate profile and preferences. Use the existing CLI and tracker; never create a parallel tracker.

Read `config/preferences.json` and `config/sources.json`. Run `uv run python -m jobsearch discover` for configured Greenhouse, Lever and Ashby boards. Verify board identifiers from official careers pages. Source failures are not zero vacancies.

Use available search/browser tools for other sources. Verify the actual employer, current full description, work arrangement, deadline and eligibility. A company using an excluded employer's ATS is not automatically that employer. Remote-country matching is only a location heuristic; confirm actual hiring eligibility.

Import an observed listing with `uv run python -m jobsearch import --url URL`, or save JSON with company, title, location, url, description and source and use `import --file FILE`. Optional fields: posted_at, deadline, historical. Use the full description, not a search snippet. LinkedIn is a saved-search or user-provided import source; do not bypass access restrictions or automate authenticated scraping.

Prefer recent verified postings when fit is comparable. First-seen time is not publication time. Review canonical URLs and company conversations for reposts. The fit score is a keyword heuristic, not an ATS score. Rank shortlisted roles by `interview_score` (fit minus experience, seniority, language and screening penalties) and hand them on highest first. Use `status JOB_ID shortlisted` for selected roles. Do not submit during discovery.

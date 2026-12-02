---
name: create-cv
description: Create a truthful job-specific CV using the shared renderer and evidence bank.
---

# create-cv

Work from the repository root. Read `AGENTS.md` and the local candidate profile and preferences. Use the existing CLI and tracker; never create a parallel tracker.

Read `career/master-cv.md`, `career/profile.json`, `career/claims.json`, the full job description and `references/editorial.md` beside this skill. Start from the complete chronology. Preserve exact titles and dates; keep less relevant roles as factual one-line entries. Never hide gaps or invent experience.

Select only usable, source-backed claim IDs. Verify each quote in its source. Research proposals, reference papers and designs are not shipped systems. Respect candidate disclosure restrictions. Do not include confidential employer/customer information. The default summaries are templates: rewrite them from confirmed evidence.

Run `uv run python -m jobsearch prepare JOB_ID --track software --claims ID1,ID2 --editorial BRIEF.json --preview` for a comparison without replacing a submission. Omit --preview to create the current package for an unsubmitted role. Supported tracks are ai, ml, software and fde.

Read the generated cv.md and extracted PDF text. Render or open every PDF page with available tools and inspect clipping, spacing, dates, readability and links. Use the compact single-page LaTeX template in `examples/templates/catalog-cv.tex` for the final CV, following the layout rule in AGENTS.md. Keep the candidate-specific LaTeX and PDF in the private application folder. If visual tools are unavailable, state that visual review remains incomplete. A page-count check is not visual review.

Check evidence.json and manifest.json, then hand off to job-tailor. Never treat a generated package as ready to submit without content and visual review. Do not submit in this skill.

Before upload, compare the rendered CV with the private master and, when available, the actual submitted CV from a comparable role that led to an interview. Record which evidence you retained, moved or omitted and why. Check whether a reader can identify the candidate's contribution to a relevant project on the first page. Keep comparisons and outcome records in the ignored application directory.

When an existing reviewed CV fits, inspect its exact PDF and confirm the current job's requirements. Use `reuse-cv TARGET_JOB SOURCE_JOB --pdf-sha256 HASH` to select those reviewed bytes. Read the SHA-256 from the reviewed package manifest. Review the new job's letter and answers separately.

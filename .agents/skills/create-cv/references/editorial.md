# CV editorial reference

Use source-backed accomplishments, exact chronology and candidate-approved disclosure boundaries. Summaries, skills and job titles must not be inferred from a vacancy. Keep all work roles. Distinguish an awarded degree from studies or an exchange.

An optional brief is JSON:

```json
{
  "job_id": "ACTUAL_JOB_ID",
  "listing_hash": "ACTUAL_CONTENT_HASH",
  "headline": "Software Engineer",
  "summary": "A concise summary supported by the selected claims.",
  "summary_claim_ids": ["ACTUAL_SELECTED_CLAIM_ID"]
}
```

Get IDs/hash from `show JOB_ID`. Headline: 1–16 words. Summary: 1–80 words. Select 1–16 distinct usable claims with --claims. Every summary claim must be selected.

Optional fields: experience_sections (objects with title and ids), omit_context_ids, projects_first (boolean), skills (supported strings), layout ("two-page"), page_break_before (an actual section heading, with two-page layout). Include **all** profile experience IDs when supplying custom sections. Titles and dates come from the profile. Unknown fields are rejected.

Default PDF rendering uses ReportLab; no LaTeX installation is required. Two-page layout inserts a break before the named heading and rejects outputs that do not have exactly two pages. Do not add weak material to fill space. Remove repetition before shrinking text. The bundled serif fonts suit English and Latin-script CVs; other scripts require a suitable embedded font and visual validation.

Review the rendered PDF, extracted text, name, contact details, every role/date, source claims, link destinations and page boundaries. Never send the private evidence report to an employer.

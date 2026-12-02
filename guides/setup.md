# Set up your private candidate record

Run init before doctor or serve. Init does not overwrite files. Commands run from the repository root. Use `uv run python -m jobsearch --help` for the actual command interface.

The starter profile shows the required shape. Keep name, email, phone, location, linkedin, github, experience, education, tracks and review_notes. Empty optional contact links may be empty strings. Each experience entry has a unique id, company, title and exact dates. Keep ai, ml, software and fde track keys; write truthful headline/summary values for each. Delete optional cv_education overrides unless intentionally reviewed. Unknown application facts remain null.

Claims are a JSON array. Each claim has id, experience_id (a profile role ID, or project), bullet, quote, source (repository-relative), tags, tracks and status. Use usable only for verified employer-safe claims. Project claims can have project_title. Additional support_quotes must also appear verbatim in the source. A matching quote establishes traceability, not truth or authorship: verify those separately. Optional role context needs context_source and context_quote. Optional skill_evidence entries have skills, source and quote.

Every role appears in the default CV even if it has no selected bullet. A custom editorial section list must include every role. Never change dates or titles to conceal gaps.

Preferences: cities and role_terms are lists; timezone is an IANA name such as Europe/London. remote_country is null or a country name to look for alongside “remote” in the listing location. This is a conservative string match, not automatic cross-border eligibility determination. Excluded employers are normalized name fragments; domains match exact hostnames. Verify that exclusions are not overly broad.

Sources start empty. Example shape (replace the fictional board identifier with one observed on the employer's official careers page):

```json
{"boards":[{"id":"example","provider":"greenhouse","board":"OBSERVED_BOARD_ID","company":"Example Hiring Company","enabled":true}],"career_pages":[],"searches":[]}
```

Providers: greenhouse, lever, ashby. Career-page/search entries are links for agent/manual discovery; they are not automatically scraped as board APIs.

The default PDFs use Latin-script serif fonts. Inspect non-English names and accented characters carefully; non-Latin scripts need a renderer font change. A source quote passing doctor does not establish CV visual quality.

## Confirmed form answers

Keep dated confirmations in an ignored file such as `career/application-facts.md`. Record the answer, confirmation date, employer or form it applies to, and any disclosure limits. Check this file against the generated answers before filling a live form. Use the most recent applicable confirmation and ask about required unknowns. Keep reusable profile fields current. Free-form notes are reviewed by the applicant or agent and are not automatically imported.

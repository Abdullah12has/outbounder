# Command reference

Prefix commands below with `uv run python -m jobsearch`. Replace uppercase placeholders with actual IDs or paths. Run --help or COMMAND --help for full options.

| Command | Purpose |
|---|---|
| init / doctor | Initialize/index local data; validate evidence |
| serve / list / show JOB_ID | Dashboard and tracker inspection |
| discover / run --prepare 5 | Discover; optionally draft a bounded batch |
| import --url URL | Import a public structured job listing |
| import --file FILE.json | Import a full description from JSON |
| search 'query' | Search private evidence |
| prepare JOB_ID --track software | Generate a draft package |
| prepare JOB_ID --claims ID1,ID2 --editorial FILE.json --preview | Evidence-selected comparison |
| reuse-cv TARGET_JOB SOURCE_JOB --pdf-sha256 HASH | Create a target package using the exact reviewed PDF from the source job |
| edit-letter JOB_ID --file LETTER.md | Version a reviewed letter |
| form-plan JOB_ID --file FIELDS.json | Map observed form fields |
| status JOB_ID shortlisted | Prioritize a role |
| status JOB_ID applying | Begin an authorized application attempt |
| status JOB_ID applied --receipt REAL_CONFIRMATION | Record confirmed submission |
| status JOB_ID submission_uncertain | Stop and reconcile an ambiguous attempt |
| research JOB_ID URL | Bounded public company research |
| contact JOB_ID --file CONTACT.json | Add a sourced professional contact |
| verify-contact CONTACT_ID | Check source text |
| draft JOB_ID CONTACT_ID --subject SUBJECT --body-file BODY.txt | Create a reviewed-message candidate |
| approve-mail DRAFT_ID CONTENT_HASH | Bind approval to exact recipient/content |
| send-mail DRAFT_ID | Authorized SMTP dispatch |
| record-external-mail DRAFT_ID --message-id REAL_ID --receipt REAL_RECEIPT | Record an authorized connector send instead |
| sync-mail | Read replies to tracked outbound threads |
| response JOB_ID --file RESPONSE.json | Import a real ATS/recruiter reply |
| status JOB_ID interview | Record an invitation |
| interview JOB_ID --round 1 --stage technical --when ISO_TIMESTAMP | Version interview preparation |

Job JSON: company, title, location, url, description; optional source, posted_at, deadline, historical. Include the full description.

Field JSON is an array, for example:
```json
[{"label":"Full name","profile_key":"name","required":true},
 {"label":"Available start date","answer":null,"required":true}]
```
Use observed labels. Available profile keys are defined in jobsearch/forms.py; other answers require source: "candidate-confirmed". Null required answers block readiness and must be resolved.

Contact JSON: name, role, address, source_url, quote. Response JSON: message_id, sender, subject, body; optional received_at. Real IDs and exact source quotes are required; examples are not receipts.

Mail draft approval is a content check; it does not replace the user's permission to dispatch. Choose SMTP or a connector once. If a result is uncertain, inspect provider records before retrying.

---
name: job-outreach
description: Send an explicitly authorized, brief professional follow-up using a verified public contact.
---

# job-outreach

Work from the repository root. Read `AGENTS.md` and the local candidate profile and preferences. Use the existing CLI and tracker; never create a parallel tracker.

Start from a confirmed application and inspect prior conversation history. Look for the named hiring contact in the job ad or official team/recruiting page. Use `research JOB_ID URL` if useful. A discovered address is not verified identity; never guess email patterns or use private contacts.

Create contact JSON with name, role, address, source_url and an exact quote. Run `contact JOB_ID --file FILE` and `verify-contact CONTACT_ID`. Independently verify the person is relevant to this opening.

Draft at most five short nonempty lines and 75 words including greeting/signature. No links, attachments, tracking or automatic signatures. Say you applied and ask one substantive role question not already answered by the listing. Use truthful intent and public-safe evidence; no confidential current-work details.

Use `draft JOB_ID CONTACT_ID --subject SUBJECT --body-file FILE`. Inspect the exact recipient/body and approve its content hash using `approve-mail DRAFT_ID CONTENT_HASH`. Send only with explicit user authorization for outreach. `send-mail DRAFT_ID` uses configured SMTP; if a connector sends instead, use `record-external-mail DRAFT_ID --message-id REAL_ID --receipt REAL_RECEIPT`. Never send through both.

Uncertain delivery requires provider reconciliation before any retry. Stop generic outreach on a reply, rejection or opt-out. Due dates are review reminders, not permission to auto-send. At most one relevant follow-up unless invited.

---
name: job-responses
description: Link real recruiter replies and invitations to the correct application records.
---

# job-responses

Work from the repository root. Read `AGENTS.md` and the local candidate profile and preferences. Use the existing CLI and tracker; never create a parallel tracker.

Run `sync-mail` only within the user's authorized mailbox scope when IMAP is configured. It follows recorded outbound Message-IDs; it does not monitor every ATS message. With a connected email tool, search within the authorized job-search scope.

Match responses to the actual application using IDs or exact company and role. Do not guess when multiple roles match. Import JSON with message_id, sender, subject, body and optional received_at using `response JOB_ID --file FILE`. Preserve real IDs for deduplication.

Read the message: classification is a suggestion. Acknowledgements and out-of-office replies are not positive responses. A real reply stops generic follow-ups; opt-outs suppress outreach. For an invitation, record timezone, format, duration and homework, transition to interview and use job-interview. Never accept an offer or negotiate a binding commitment without explicit instruction.

Report meaningful changes and unresolved matches. Do not send replies unless separately authorized.

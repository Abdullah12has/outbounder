---
name: job-apply
description: Complete an authorized live application and record the actual confirmation.
---

# job-apply

Work from the repository root. Read `AGENTS.md` and the local candidate profile and preferences. Use the existing CLI and tracker; never create a parallel tracker.

Require the user's authorization for this application or an existing bounded campaign. Inspect the current package and actual employer form. Review every upload, answer and declaration before submission. Follow the active browser tool's login, upload, CAPTCHA and legal-term rules; never bypass restrictions. Ask the user to complete unsupported steps.

Map observed fields to profile keys using `uv run python -m jobsearch form-plan JOB_ID --file FIELDS.json`. See guides/commands.md for the format. Unknown required answers must be resolved before proceeding; custom answers require candidate confirmation. A prepared package or form plan is not a submission.

Set `status JOB_ID applying` before the authorized attempt. Upload the reviewed employer-facing CV and letter only; never upload evidence.json, raw sources, account secrets or internal logs. Inspect the final form and submit once within the user's scope.

Record `status JOB_ID applied --receipt REAL_CONFIRMATION` only after actual confirmation. For an ambiguous result use `status JOB_ID submission_uncertain`, inspect the provider's confirmation/history and reconcile before retrying. Never retry a potentially completed submission automatically. Respect existing company interview/offer context; an additional application needs deliberate review and --acknowledge-existing-process with a meaningful note.

Before filling the form, check the private dated application facts described in guides/setup.md for updated answers and employer-specific disclosure limits.

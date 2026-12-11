import argparse
import json
import sys
from pathlib import Path

from . import discovery, forms, knowledge, mail, matching, settings, store, workflow


def main():
    parser = argparse.ArgumentParser(description="Local job application workspace")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ["init", "doctor", "list", "sync-mail"]:
        commands.add_parser(name)
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=8765)
    discover = commands.add_parser("discover")
    discover.add_argument("--source")
    imp = commands.add_parser("import")
    imp.add_argument("--file", type=Path)
    imp.add_argument("--url")
    imp.add_argument("--company")
    imp.add_argument("--title")
    imp.add_argument("--location")
    prep = commands.add_parser("prepare")
    prep.add_argument("job_id")
    prep.add_argument("--track", choices=["ai", "ml", "software", "fde"])
    prep.add_argument("--claims", help="Comma-separated evidence IDs")
    prep.add_argument("--editorial", type=Path, help="Source-reviewed role-specific CV brief JSON")
    prep.add_argument("--preview", action="store_true", help="Create a comparison package without replacing tracker state")
    reuse = commands.add_parser("reuse-cv", help="Prepare with an unchanged reviewed CV")
    reuse.add_argument("job_id")
    reuse.add_argument("source_job_id")
    reuse.add_argument("--pdf-sha256", required=True)
    letter = commands.add_parser("edit-letter")
    letter.add_argument("job_id")
    letter.add_argument("--file", type=Path, required=True)
    form = commands.add_parser("form-plan")
    form.add_argument("job_id")
    form.add_argument("--file", type=Path, required=True)
    search = commands.add_parser("search")
    search.add_argument("query")
    for name in ["show", "interview"]:
        p = commands.add_parser(name)
        p.add_argument("job_id")
        if name == "interview":
            p.add_argument("--when")
            p.add_argument("--stage", default="technical")
            p.add_argument("--interviewer")
            p.add_argument("--round", type=int, dest="round_number")
    research = commands.add_parser("research")
    research.add_argument("job_id")
    research.add_argument("url")
    status = commands.add_parser("status")
    status.add_argument("job_id")
    status.add_argument("status", choices=list(store.TRANSITIONS))
    status.add_argument("--receipt")
    status.add_argument("--note", default="")
    status.add_argument("--next-action-at")
    status.add_argument("--acknowledge-existing-process", action="store_true")
    contact = commands.add_parser("contact")
    contact.add_argument("job_id")
    contact.add_argument("--file", type=Path, required=True)
    verify = commands.add_parser("verify-contact")
    verify.add_argument("contact_id")
    draft = commands.add_parser("draft")
    draft.add_argument("job_id")
    draft.add_argument("contact_id")
    draft.add_argument("--subject")
    draft.add_argument("--body-file", type=Path)
    for name in ["approve-mail", "send-mail"]:
        p = commands.add_parser(name)
        p.add_argument("draft_id")
        if name == "approve-mail":
            p.add_argument("content_hash")
    response = commands.add_parser("response")
    response.add_argument("job_id")
    response.add_argument("--file", type=Path, required=True)
    external = commands.add_parser("record-external-mail")
    external.add_argument("draft_id")
    external.add_argument("--message-id", required=True)
    external.add_argument("--receipt", required=True)
    run = commands.add_parser("run")
    run.add_argument("--prepare", type=int, default=0, help="Prepare up to N matching roles; never submits or emails")
    args = parser.parse_args()
    store.init()
    try:
        c = args.command
        if c == "serve":
            import uvicorn

            uvicorn.run("jobsearch.app:app", host="127.0.0.1", port=args.port)
            return
        if c == "init":
            settings.initialize_workspace()
            result = knowledge.index_documents()
        elif c == "doctor":
            result = {
                "claims": len(matching.claims()),
                "evidence_errors": matching.validate_claims(),
                "connections": mail.connection_status(),
                "data": str(settings.DATA),
                "artifacts": str(settings.ARTIFACTS),
                "excluded": settings.preferences()["excluded_employers"],
            }
        elif c == "list":
            result = [
                {
                    **{k: j[k] for k in ["id", "company", "title", "location", "status", "score"]},
                    "interview_score": (j.get("fit") or {}).get("interview", {}).get("score"),
                }
                for j in store.jobs()
            ]
        elif c == "discover":
            result = discovery.discover(args.source)
        elif c == "import":
            if args.file:
                data = json.loads(args.file.read_text())
                result = [store.upsert_job(x) for x in data] if isinstance(data, list) else store.upsert_job(data)
            elif args.url:
                result = discovery.import_url(args.url, args.company, args.title, args.location)
            else:
                raise ValueError("Supply --file or --url")
        elif c == "reuse-cv":
            result = workflow.prepare(args.job_id, reviewed=(args.source_job_id, args.pdf_sha256))
        elif c == "prepare":
            result = workflow.prepare(args.job_id, args.track, args.claims.split(",") if args.claims else None,
                                      json.loads(args.editorial.read_text()) if args.editorial else None, args.preview)
        elif c == "show":
            result = store.get_job(args.job_id)
        elif c == "edit-letter":
            result = workflow.edit_letter(args.job_id, args.file.read_text())
        elif c == "form-plan":
            result = forms.save_plan(args.job_id, json.loads(args.file.read_text()))
        elif c == "search":
            knowledge.index_documents()
            result = knowledge.search(args.query)
        elif c == "research":
            result = discovery.research(args.job_id, args.url)
        elif c == "status":
            result = store.transition(
                args.job_id,
                args.status,
                args.receipt,
                args.note,
                args.next_action_at,
                args.acknowledge_existing_process,
            )
        elif c == "interview":
            result = workflow.interview_prep(args.job_id, args.when, args.stage, args.interviewer, args.round_number)
        elif c == "contact":
            result = mail.contact(args.job_id, **json.loads(args.file.read_text()))
        elif c == "verify-contact":
            result = mail.verify_contact(args.contact_id)
        elif c == "draft":
            result = mail.draft(
                args.job_id, args.contact_id, args.subject, args.body_file.read_text() if args.body_file else None
            )
        elif c == "approve-mail":
            result = mail.approve(args.draft_id, args.content_hash)
        elif c == "send-mail":
            result = mail.send(args.draft_id)
        elif c == "record-external-mail":
            result = mail.record_external_send(args.draft_id, args.message_id, args.receipt)
        elif c == "sync-mail":
            result = mail.sync_mail()
        elif c == "response":
            result = mail.ingest_message(args.job_id, **json.loads(args.file.read_text()))
        elif c == "run":
            result = {"discovery": discovery.discover(), "prepared": []}
            count = min(max(args.prepare, 0), settings.preferences()["max_prepared_per_run"])
            eligible = [
                j
                for j in store.jobs()
                if j["status"] in {"discovered", "shortlisted"}
                and j["fit"]["target_location"]
                and j["fit"]["target_role"]
                and not j["historical"]
                and "Application deadline has passed." not in j["fit"]["flags"]
            ]
            for j in eligible[:count]:
                result["prepared"].append(workflow.prepare(j["id"]))
        else:
            raise ValueError("Unknown command")
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (ValueError, KeyError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

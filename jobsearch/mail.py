import email
import email.policy
import imaplib
import os
import re
import smtplib
import ssl
import uuid
from email.message import EmailMessage
from email.utils import getaddresses, make_msgid

from . import settings, store
from .discovery import fetch_page
from .workflow import role_question

EMAIL = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def contact(job_id, name, role, address, source_url, quote):
    job = store.get_job(job_id)
    if store.excluded(job["company"], job["url"]):
        raise ValueError("Employer excluded")
    address = address.strip().lower()
    if not EMAIL.fullmatch(address) or any("\n" in x or "\r" in x for x in [name, role, address]):
        raise ValueError("Invalid contact")
    if not name.strip() or not role.strip() or len(quote.strip()) < 20:
        raise ValueError("Name, role and a supporting source passage are required")
    source_url = store.canonical_url(source_url)
    id = store.digest([job_id, address])[:16]
    with store.connect() as db:
        db.execute(
            "INSERT INTO contacts(id,job_id,name,role,email,source_url,quote,created_at) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(job_id,email) DO UPDATE SET name=excluded.name,role=excluded.role,source_url=excluded.source_url,quote=excluded.quote,verified=0",
            (id, job_id, name, role, address, source_url, quote, store.now()),
        )
        # A changed recipient record invalidates previous review.
        db.execute(
            "UPDATE outreach SET approved_hash=NULL,status='draft' WHERE contact_id=? AND status='approved'", (id,)
        )
    return {"id": id, "verified": False}


def verify_contact(contact_id):
    with store.connect() as db:
        row = db.execute("SELECT * FROM contacts WHERE id=?", (contact_id,)).fetchone()
        if not row:
            raise ValueError("Contact not found")
        c = dict(row)
    page, _ = fetch_page(c["source_url"])

    def normalize(value):
        return " ".join(value.lower().split())

    text = normalize(page.text + " " + " ".join(page.mailto))
    if normalize(c["quote"]) not in text or c["email"].lower() not in text or normalize(c["name"]) not in text:
        raise ValueError("Source does not substantiate the name, email and supporting passage together")
    with store.connect() as db:
        db.execute("UPDATE contacts SET verified=1 WHERE id=?", (contact_id,))
        store.event(
            db,
            c["job_id"],
            "contact_verified",
            {
                "contact_id": contact_id,
                "source_url": c["source_url"],
                "scope": "Published name and address; relationship to this role still needs review.",
            },
        )
    return {"id": contact_id, "verified": True}


def validate_outreach(body):
    if len([line for line in body.splitlines() if line.strip()]) > 5 or len(body.split()) > 75:
        raise ValueError("Keep outreach to five short nonempty lines and at most 75 words")
    if re.search(r"https?://|www\.|\b[\w-]+\.(?:com|org|net|io|ai|fi|dev)\b|<a\b", body, re.I):
        raise ValueError("Hiring-manager outreach must not contain links")


def draft(job_id, contact_id, subject=None, body=None):
    job = store.get_job(job_id)
    if not job["application_at"]:
        raise ValueError("Record the completed application before preparing post-application outreach")
    with store.connect() as db:
        c = db.execute("SELECT * FROM contacts WHERE id=? AND job_id=?", (contact_id, job_id)).fetchone()
        if not c:
            raise ValueError("Contact must belong to this job")
        prior = db.execute(
            "SELECT o.id,o.status FROM outreach o JOIN contacts c ON c.id=o.contact_id WHERE lower(c.email)=lower(?) AND o.status IN ('draft','approved','sending','sent','uncertain')",
            (c["email"],),
        ).fetchone()
        if prior:
            raise ValueError(
                "Outreach already exists for this person. Review the existing conversation instead of starting another cold contact."
            )
        if db.execute(
            "SELECT 1 FROM outreach WHERE job_id=? AND status IN ('draft','approved','sending','sent','uncertain')",
            (job_id,),
        ).fetchone():
            raise ValueError("An outreach message already exists for this application; review its history")
        subject = subject or f"{job['company']}: {job['title']} priorities"
        body = body or (
            f"Hi {c['name']},\nI applied for the {job['title']} role at {job['company']}.\n"
            f"{role_question(job)}\nBest, {settings.profile()['name']}"
        )
        if any(x in subject for x in ["\n", "\r"]):
            raise ValueError("Subject cannot contain line breaks")
        validate_outreach(body)
        if len(body.split()) < 15 or not subject.strip():
            raise ValueError("A meaningful message and nonempty subject are required")
        id = uuid.uuid4().hex[:16]
        hash = store.digest([c["email"], subject, body])
        db.execute(
            "INSERT INTO outreach(id,job_id,contact_id,subject,body,content_hash,created_at) VALUES(?,?,?,?,?,?,?)",
            (id, job_id, contact_id, subject, body, hash, store.now()),
        )
        return {
            "id": id,
            "recipient": c["email"],
            "subject": subject,
            "body": body,
            "content_hash": hash,
            "status": "draft",
        }


def get_draft(id, db):
    row = db.execute(
        "SELECT o.*,c.email,c.verified,c.name,c.source_url FROM outreach o JOIN contacts c ON c.id=o.contact_id WHERE o.id=?",
        (id,),
    ).fetchone()
    if not row:
        raise ValueError("Draft not found")
    return dict(row)


def approve(id, expected_hash):
    with store.connect() as db:
        d = get_draft(id, db)
        if d["status"] not in {"draft", "approved"}:
            raise ValueError("Message already dispatched or outcome needs reconciliation")
        if not d["verified"]:
            raise ValueError("Verify the public contact source first")
        if db.execute(
            "SELECT 1 FROM outreach o JOIN contacts c ON c.id=o.contact_id WHERE lower(c.email)=lower(?) AND o.id<>? AND o.status IN ('sending','sent','uncertain')",
            (d["email"], id),
        ).fetchone():
            raise ValueError("This recipient already has a conversation or unresolved send; review that history")
        actual = store.digest([d["email"], d["subject"], d["body"]])
        if expected_hash != actual:
            raise ValueError("The message changed since review")
        validate_outreach(d["body"])
        db.execute("UPDATE outreach SET approved_hash=?,status='approved' WHERE id=?", (actual, id))
    return {"id": id, "status": "approved"}


def connection_status():
    return {
        "smtp_configured": all(os.environ.get(x) for x in ["SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "MAIL_FROM"]),
        "imap_configured": all(os.environ.get(x) for x in ["IMAP_HOST", "IMAP_USER", "IMAP_PASSWORD"]),
    }


def record_external_send(id, message_id, receipt):
    if not message_id or not receipt:
        raise ValueError("Provider message ID and receipt are required")
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        d = get_draft(id, db)
        if d["status"] != "approved" or d["approved_hash"] != store.digest([d["email"], d["subject"], d["body"]]):
            raise ValueError("Only the exact approved, unsent draft can be recorded")
        db.execute("UPDATE outreach SET status='sent',sent_at=?,message_id=? WHERE id=?", (store.now(), message_id, id))
        store.event(
            db,
            d["job_id"],
            "external_mail_sent",
            {"draft_id": id, "provider_receipt": receipt, "message_id": message_id},
        )
    return {"id": id, "status": "sent", "channel": "external_connector"}


def send(id):
    if not connection_status()["smtp_configured"]:
        raise ValueError("Configure SMTP_HOST, SMTP_USER, SMTP_PASSWORD and MAIL_FROM in the local .env first")
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        d = get_draft(id, db)
        j = dict(db.execute("SELECT * FROM jobs WHERE id=?", (d["job_id"],)).fetchone())
        if store.excluded(j["company"], j["url"]):
            raise ValueError("Employer excluded")
        if j["status"] not in {"applied"} or j["response_at"]:
            raise ValueError("Outreach stopped: this application is no longer awaiting its first response")
        if db.execute(
            "SELECT 1 FROM jobs WHERE lower(company)=lower(?) AND id<>? AND status IN ('interview','offer','accepted')",
            (j["company"], j["id"]),
        ).fetchone():
            raise ValueError(
                "An active interview or offer exists at this company; continue that conversation instead of cold outreach"
            )
        if db.execute(
            "SELECT 1 FROM outreach o JOIN contacts c ON c.id=o.contact_id WHERE lower(c.email)=lower(?) AND o.id<>? AND o.status IN ('sending','sent','uncertain')",
            (d["email"], id),
        ).fetchone():
            raise ValueError("This person was already contacted for another application")
        if db.execute("SELECT 1 FROM suppressions WHERE email IN (?, '*')", (d["email"],)).fetchone():
            raise ValueError("Recipient or all outreach is suppressed")
        if (
            not d["verified"]
            or d["status"] != "approved"
            or d["approved_hash"] != store.digest([d["email"], d["subject"], d["body"]])
        ):
            raise ValueError("Review and approve this exact recipient and message before sending")
        validate_outreach(d["body"])
        message_id = make_msgid(domain=settings.profile()["email"].split("@")[1])
        db.execute("UPDATE outreach SET status='sending',message_id=? WHERE id=?", (message_id, id))
    msg = EmailMessage()
    msg["From"] = os.environ["MAIL_FROM"]
    msg["To"] = d["email"]
    msg["Subject"] = d["subject"]
    msg["Message-ID"] = message_id
    msg.set_content(d["body"])
    # Never automatically retry a failed SMTP send: failure may happen after acceptance.
    try:
        port = int(os.environ.get("SMTP_PORT", "465"))
        if port == 465:
            smtp = smtplib.SMTP_SSL(os.environ["SMTP_HOST"], port, context=ssl.create_default_context(), timeout=30)
        else:
            smtp = smtplib.SMTP(os.environ["SMTP_HOST"], port, timeout=30)
            smtp.starttls(context=ssl.create_default_context())
        with smtp:
            smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            refused = smtp.send_message(msg)
            if refused:
                raise ValueError("Recipient refused")
    except Exception:
        with store.connect() as db:
            db.execute("UPDATE outreach SET status='uncertain' WHERE id=?", (id,))
            store.event(db, d["job_id"], "mail_uncertain", {"id": id, "message_id": message_id})
        raise ValueError(
            "Delivery outcome uncertain. Check Sent/mail provider using the saved Message-ID before any retry."
        ) from None
    with store.connect() as db:
        db.execute("UPDATE outreach SET status='sent',sent_at=? WHERE id=?", (store.now(), id))
        store.event(db, d["job_id"], "mail_sent", {"id": id, "message_id": message_id})
    return {"id": id, "status": "sent", "message_id": message_id}


def classify(subject, body):
    text = (subject + " " + body).lower()
    if any(x in text for x in ["out of office", "automatic reply", "automated response"]):
        return "automatic_reply"
    if any(x in text for x in ["unfortunately", "not moving forward", "not been selected", "other candidates"]):
        return "rejection_candidate"
    if any(x in text for x in ["invite you", "schedule a call", "availability for", "meet the team"]):
        return "interview_candidate"
    if any(x in text for x in ["application received", "received your application", "thank you for applying"]):
        return "acknowledgement"
    if any(x in text for x in ["interview", "schedule a call", "availability for", "meet the team"]):
        return "interview_candidate"
    return "reply_needs_review"


def ingest_message(job_id, message_id, sender, subject, body, received_at=None):
    job = store.get_job(job_id)
    kind = classify(subject, body)
    with store.connect() as db:
        cur = db.execute(
            "INSERT OR IGNORE INTO messages(id,job_id,sender,subject,body,classification,received_at) VALUES(?,?,?,?,?,?,?)",
            (message_id, job_id, sender, subject, body[:30000], kind, received_at or store.now()),
        )
        if not cur.rowcount:
            return {"duplicate": True, "classification": kind}
        if kind not in {"acknowledgement", "automatic_reply"} and job["application_at"]:
            db.execute(
                "UPDATE jobs SET response_at=?,status=CASE WHEN status='applied' THEN 'responded' ELSE status END,next_action_at=NULL WHERE id=?",
                (store.now(), job_id),
            )
        if re.search(r"unsubscribe|do not contact|stop emailing|remove me", body, re.I):
            addresses = getaddresses([sender])
            for _, address in addresses:
                if address:
                    db.execute(
                        "INSERT OR REPLACE INTO suppressions VALUES(?,?)",
                        (address.lower(), "Recipient requested no further email"),
                    )
        store.event(db, job_id, "message_received", {"message_id": message_id, "classification": kind})
    return {
        "classification": kind,
        "needs_review": kind in {"interview_candidate", "rejection_candidate", "reply_needs_review"},
    }


def sync_mail():
    if not connection_status()["imap_configured"]:
        raise ValueError("Configure IMAP_HOST, IMAP_USER and IMAP_PASSWORD first")
    with store.connect() as db:
        tracked = {
            r["message_id"]: r["job_id"]
            for r in db.execute("SELECT message_id,job_id FROM outreach WHERE message_id IS NOT NULL")
        }
    if not tracked:
        return {"imported": 0, "note": "No tracked outreach threads. Import ATS responses explicitly by job ID."}
    imported = 0
    with imaplib.IMAP4_SSL(os.environ["IMAP_HOST"], int(os.environ.get("IMAP_PORT", "993"))) as client:
        client.login(os.environ["IMAP_USER"], os.environ["IMAP_PASSWORD"])
        client.select("INBOX", readonly=True)
        for message_id, job_id in tracked.items():
            status, data = client.uid("search", None, "HEADER", "References", '"' + message_id + '"')
            if status != "OK":
                continue
            for uid in data[0].split()[-25:]:
                status, raw = client.uid("fetch", uid, "(BODY.PEEK[])")
                if status != "OK":
                    continue
                msg = email.message_from_bytes(
                    next(x[1] for x in raw if isinstance(x, tuple)), policy=email.policy.default
                )
                part = msg.get_body(preferencelist=("plain", "html"))
                body = part.get_content() if part else ""
                if part and part.get_content_type() == "text/html":
                    from .discovery import html_text

                    body = html_text(body)
                result = ingest_message(
                    job_id,
                    str(msg.get("Message-ID") or store.digest([job_id, str(uid), body])),
                    str(msg.get("From", "")),
                    str(msg.get("Subject", "")),
                    body,
                )
                imported += not result.get("duplicate", False)
    return {
        "imported": imported,
        "scope": "Only replies referencing tracked outreach Message-IDs; ATS emails need explicit import.",
    }

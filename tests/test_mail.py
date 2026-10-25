import pytest

from jobsearch import mail, store, workflow


@pytest.mark.parametrize("body", ["Hello\n" * 6, "word " * 76, "See https://example.com", "See portfolio.dev"])
def test_outreach_rejects_long_messages_and_links(body):
    with pytest.raises(ValueError):
        mail.validate_outreach(body)


def test_default_outreach_has_no_current_work_details(application):
    job, contact = application
    body = mail.draft(job["id"], contact["id"])["body"]
    assert len(body.splitlines()) <= 5
    assert "current work" not in body.lower()
    mail.validate_outreach(body)


@pytest.fixture
def application(job):
    workflow.prepare(job["id"])
    store.transition(job["id"], "applied", receipt="fixture-only")
    c = mail.contact(
        job["id"],
        "Example Manager",
        "Hiring manager",
        "manager@example.org",
        "https://example.org/team",
        "Example Manager leads the AI engineering team.",
    )
    with store.connect() as db:
        db.execute("UPDATE contacts SET verified=1 WHERE id=?", (c["id"],))
    return job, c


def test_acknowledgement_is_not_counted_as_real_response(application):
    job, _ = application
    mail.ingest_message(
        job["id"], "<ack>", "recruiting@example.org", "Application received", "We received your application."
    )
    assert store.get_job(job["id"])["response_at"] is None


def test_out_of_office_subject_mentions_interview_without_becoming_invitation():
    assert mail.classify("Automatic reply: interview", "I am out of office") == "automatic_reply"


def test_real_reply_stops_followup_and_is_deduplicated(application):
    job, _ = application
    data = (
        job["id"],
        "<reply>",
        "manager@example.org",
        "Interview invitation",
        "Please share your availability for an interview.",
    )
    assert mail.ingest_message(*data)["classification"] == "interview_candidate"
    assert mail.ingest_message(*data)["duplicate"]
    changed = store.get_job(job["id"])
    assert changed["status"] == "responded" and changed["response_at"] and changed["next_action_at"] is None


def test_approval_is_bound_to_exact_recipient_and_content(application):
    job, c = application
    d = mail.draft(job["id"], c["id"])
    with pytest.raises(ValueError, match="changed"):
        mail.approve(d["id"], "wrong-hash")
    mail.approve(d["id"], d["content_hash"])
    with store.connect() as db:
        db.execute("UPDATE outreach SET body='changed' WHERE id=?", (d["id"],))
    with pytest.raises(ValueError, match="exact approved"):
        mail.record_external_send(d["id"], "provider-id", "receipt")


def test_unverified_contact_cannot_be_approved(application):
    job, c = application
    with store.connect() as db:
        db.execute("UPDATE contacts SET verified=0 WHERE id=?", (c["id"],))
    d = mail.draft(job["id"], c["id"])
    with pytest.raises(ValueError, match="Verify"):
        mail.approve(d["id"], d["content_hash"])


def test_duplicate_outreach_is_rejected(application):
    job, c = application
    mail.draft(job["id"], c["id"])
    with pytest.raises(ValueError, match="already exists"):
        mail.draft(job["id"], c["id"])


def test_same_contact_cannot_receive_separate_cold_emails_for_two_roles(application):
    job, c = application
    mail.draft(job["id"], c["id"])
    second = store.upsert_job({**job, "url": "https://example.org/role-2", "title": "Software Engineer"})
    workflow.prepare(second["id"])
    store.transition(second["id"], "applied", receipt="fixture-2")
    other = mail.contact(
        second["id"],
        "Example Manager",
        "Hiring manager",
        "manager@example.org",
        "https://example.org/team",
        "Example Manager leads the AI engineering team.",
    )
    with pytest.raises(ValueError, match="existing conversation"):
        mail.draft(second["id"], other["id"])


def test_smtp_timeout_never_retries_a_possibly_sent_email(application, monkeypatch):
    job, c = application
    d = mail.draft(job["id"], c["id"])
    mail.approve(d["id"], d["content_hash"])
    for key in ["SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "MAIL_FROM"]:
        monkeypatch.setenv(key, "test@example.org")
    calls = []

    def timeout(*args, **kwargs):
        calls.append(1)
        raise TimeoutError("provider may have accepted")

    monkeypatch.setattr(mail.smtplib, "SMTP_SSL", timeout)
    with pytest.raises(ValueError, match="uncertain"):
        mail.send(d["id"])
    with pytest.raises(ValueError, match="Review and approve"):
        mail.send(d["id"])
    assert len(calls) == 1


def test_optout_records_suppression(application):
    job, _ = application
    mail.ingest_message(
        job["id"], "<optout>", "Example Manager <manager@example.org>", "Re: role", "Please do not contact me again."
    )
    with store.connect() as db:
        assert db.execute("SELECT 1 FROM suppressions WHERE email='manager@example.org'").fetchone()


def test_invitation_and_rejection_override_polite_acknowledgement():
    assert (
        mail.classify("Next steps", "Thank you for applying. We invite you to an interview.") == "interview_candidate"
    )
    assert (
        mail.classify("Application update", "Thank you for applying. Unfortunately, not moving forward.")
        == "rejection_candidate"
    )

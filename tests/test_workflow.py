import json
from datetime import datetime, timezone

import pytest
from pypdf import PdfReader

from jobsearch import matching, settings, store, workflow


def test_excluded_employer_blocks_even_manual_import(job):
    with pytest.raises(ValueError, match="excluded"):
        store.upsert_job({**job, "company": "Example Current Employer", "url": "https://example.org/other"})
    assert len(store.jobs()) == 1


def test_external_employer_on_third_party_ats_is_not_current_employer():
    assert not store.excluded("Different Employer Oy", "https://ats.example.com/apply/123")
    assert store.excluded("Example Current Employer", "https://ats.example.com/apply/123")


def test_expired_listing_cannot_be_applied_to(job):
    store.upsert_job({**job, "deadline": "2000-01-01"})
    workflow.prepare(job["id"])
    with pytest.raises(ValueError, match="deadline"):
        store.transition(job["id"], "applying")


@pytest.mark.parametrize(
    "deadline,current,expired",
    [
        ("2026-10-14", "2026-10-14T12:00:00+00:00", False),
        ("2026-10-14", "2026-10-14T20:59:59+00:00", False),
        ("2026-10-14", "2026-10-14T21:00:00+00:00", True),
        ("2026-10-14T14:00:00+03:00", "2026-10-14T12:00:00+00:00", True),
    ],
)
def test_deadline_uses_whole_local_day_only_when_time_unspecified(job, monkeypatch, deadline, current, expired):
    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.fromisoformat(current).astimezone(tz or timezone.utc)

    prefs = settings.preferences()
    prefs["timezone"] = "Europe/Helsinki"
    monkeypatch.setattr(settings, "preferences", lambda: prefs)
    monkeypatch.setattr(matching, "datetime", FixedDateTime)
    flags = matching.assess({**job, "deadline": deadline})["flags"]
    assert ("Application deadline has passed." in flags) is expired


def test_unsubstantiated_technology_is_flagged_for_review(job):
    fit = matching.assess({**job, "description": job["description"] + " We use Terraform and Snowflake."})
    assert {"Terraform", "Snowflake"} <= set(fit["skills_to_verify"])


def test_tracking_parameters_deduplicate_and_preserve_state(job):
    store.transition(job["id"], "shortlisted")
    duplicate = store.upsert_job({**job, "url": job["url"] + "?utm_source=linkedin&gh_src=123"})
    assert duplicate["id"] == job["id"]
    assert duplicate["status"] == "shortlisted"
    assert len(store.jobs()) == 1


def test_url_rejects_credentials_and_non_web_schemes():
    for url in ["file:///etc/passwd", "javascript:alert(1)", "https://name:secret@example.org"]:
        with pytest.raises(ValueError):
            store.canonical_url(url)


def test_cv_is_readable_sourced_and_two_pages_at_most(job):
    result = workflow.prepare(job["id"])
    folder = settings.ARTIFACTS / job["id"] / result["package"]["version"]
    reader = PdfReader(folder / "cv.pdf")
    text = " ".join(p.extract_text() for p in reader.pages)
    assert 1 <= len(reader.pages) <= 2
    assert "Alex Example" in text and "alex@example.com" in text
    assert "BSc, Computer Science" in text
    evidence = json.loads((folder / "evidence.json").read_text())
    assert len(evidence["selected_claims"]) >= 4
    assert not matching.validate_claims()
    assert workflow.package_valid(store.get_job(job["id"]))


def test_cv_uses_selected_evidence_and_retains_every_role(job):
    result = workflow.prepare(job["id"], claim_ids=["previous-api"])
    folder = settings.ARTIFACTS / job["id"] / result["package"]["version"]
    text = (folder / "cv.txt").read_text()
    assert "Built a Python and FastAPI catalog service" in text
    assert "Built a React and TypeScript catalog interface" not in text
    for role in settings.profile()["experience"]:
        assert role["company"] in text and role["dates"] in text


def test_job_change_invalidates_prepared_application(job):
    workflow.prepare(job["id"])
    store.upsert_job({**job, "description": job["description"] + " Finnish required."})
    assert not workflow.package_valid(store.get_job(job["id"]))
    with pytest.raises(ValueError, match="current"):
        store.transition(job["id"], "applied", receipt="fixture-receipt")


def test_modified_artifact_is_not_silently_approved(job):
    result = workflow.prepare(job["id"])
    (settings.ARTIFACTS / job["id"] / result["package"]["version"] / "cv.pdf").write_bytes(b"changed")
    assert not workflow.package_valid(store.get_job(job["id"]))


def test_submission_requires_receipt_and_no_duplicate_application(job):
    workflow.prepare(job["id"])
    with pytest.raises(ValueError, match="confirmation"):
        store.transition(job["id"], "applied")
    result = store.transition(job["id"], "applied", receipt="test-fixture-confirmation")
    assert result["application_at"] and result["next_action_at"]
    with pytest.raises(ValueError):
        store.transition(job["id"], "applied", receipt="second-click")


def test_uncertain_submission_is_reconciled_without_duplicate(job):
    workflow.prepare(job["id"])
    store.transition(job["id"], "applying")
    store.transition(job["id"], "submission_uncertain")
    assert store.transition(job["id"], "applied", receipt="confirmed-later")["status"] == "applied"


def test_historical_job_cannot_be_submitted(job):
    store.upsert_job({**job, "historical": True})
    workflow.prepare(job["id"])
    with pytest.raises(ValueError, match="current live"):
        store.transition(job["id"], "applied", receipt="fake")


def test_interview_transition_generates_role_pack(job):
    workflow.prepare(job["id"])
    store.transition(job["id"], "applied", receipt="test-fixture")
    result = store.transition(job["id"], "interview")
    assert result["interview"]["track"] == "ai"
    assert "RAG evaluation" in (settings.ARTIFACTS / job["id"] / "interview-prep.md").read_text()


def test_interview_rounds_preserve_earlier_material(job):
    workflow.prepare(job["id"])
    first = workflow.interview_prep(job["id"], stage="recruiter", round_number=0)
    earlier = settings.ARTIFACTS / job["id"] / "interviews" / "round-0" / first["version"] / "interview-prep.md"
    original = earlier.read_text()
    workflow.interview_prep(job["id"], stage="technical", round_number=1)
    assert earlier.read_text() == original
    assert store.get_job(job["id"])["interview"]["round_number"] == 1


def test_active_interview_requires_explicit_company_context_acknowledgement(job):
    workflow.prepare(job["id"])
    store.transition(job["id"], "applied", receipt="fixture")
    store.transition(job["id"], "interview")
    second = store.upsert_job({**job, "url": "https://example.org/second-role", "title": "Software Engineer"})
    workflow.prepare(second["id"])
    with pytest.raises(ValueError, match="active at this company"):
        store.transition(second["id"], "applying")
    assert store.transition(second["id"], "applying", acknowledge_existing_process=True)["status"] == "applying"


def test_observed_form_does_not_invent_required_answers(job, monkeypatch):
    from jobsearch.forms import save_plan

    profile = settings.profile()
    profile["requires_sponsorship"] = None
    monkeypatch.setattr(settings, "profile", lambda: profile)

    workflow.prepare(job["id"])
    result = save_plan(
        job["id"],
        [
            {"label": "Name", "profile_key": "name", "required": True},
            {"label": "Sponsorship needed?", "profile_key": "requires_sponsorship", "required": True},
        ],
    )
    assert result["unanswered_required"] == ["Sponsorship needed?"]
    assert result["fields"][1]["answer"] is None


def test_claim_selection_rejects_unknown_claims(job):
    with pytest.raises(ValueError, match="evidence IDs"):
        workflow.prepare(job["id"], claim_ids=["invented-career-achievement"])


def test_letter_edit_creates_new_version(job):
    a = workflow.prepare(job["id"])
    a["package"].update(cv_family="reviewed-product", cv_family_version="v1",
                        cv_family_pdf_sha256=a["package"]["file_hashes"]["cv.pdf"])
    with store.connect() as db:
        db.execute("UPDATE jobs SET package=? WHERE id=?", (json.dumps(a["package"]), job["id"]))
    b = workflow.edit_letter(job["id"], "A reviewed company-specific cover letter.")
    assert a["package"]["version"] != b["package"]["version"]
    assert b["package"]["file_hashes"]["cv.pdf"] == a["package"]["file_hashes"]["cv.pdf"]
    assert b["package"]["cv_family"] == "reviewed-product"
    assert b["package"]["cv_family_pdf_sha256"] == a["package"]["file_hashes"]["cv.pdf"]
    assert workflow.package_valid(store.get_job(job["id"]))


def test_editorial_preview_preserves_submission_and_letter_revision_preserves_editorial(job):
    claims = ["current-role", "previous-api", "research-eval"]
    brief = {
        "job_id": job["id"], "listing_hash": job["content_hash"],
        "headline": "Full-Stack Engineer | React and Client Delivery",
        "summary": "Built a Python API for a sample catalog.",
        "summary_claim_ids": ["previous-api"],
        "experience_sections": [
            {"title": "Industry experience", "ids": ["current", "previous"]},
            {"title": "Research", "ids": ["research"]},
        ],
        "skills": ["Python"],
    }
    workflow.prepare(job["id"], "software", claims, brief)
    revised = workflow.edit_letter(job["id"], "A tailored letter.")
    folder = settings.ARTIFACTS / job["id"] / revised["package"]["version"]
    text = (folder / "cv.txt").read_text()
    assert text.index("Example Studio") < text.index("Example Research Lab")
    assert brief["summary"] in text and revised["package"]["editorial"] == brief
    original = (folder / "cv.pdf").read_bytes()
    store.transition(job["id"], "applied", receipt="fixture")
    before = store.get_job(job["id"])
    result = workflow.prepare(job["id"], "software", claims, brief, preview=True)
    assert result["package"]["preview"]
    assert store.get_job(job["id"]) == before
    assert (folder / "cv.pdf").read_bytes() == original
    for changes in [{"skills": ["invented tool"]}, {"listing_hash": "stale"},
                    {"summary_claim_ids": ["private-claim"]},
                    {"experience_sections": [{"title": "Industry", "ids": ["current"]}]}]:
        with pytest.raises(ValueError):
            workflow.prepare(job["id"], "software", claims, {**brief, **changes}, preview=True)


def test_fit_does_not_match_ai_inside_unrelated_words(job, monkeypatch):
    prefs = settings.preferences()
    prefs["remote_country"] = "Canada"
    monkeypatch.setattr(settings, "preferences", lambda: prefs)
    assessed = matching.assess({**job, "title": "Retail coordinator", "location": "London"})
    assert not assessed["target_role"] and not assessed["target_location"]
    assert matching.assess({**job, "location": "Remote, Canada"})["target_location"]


def test_pdf_metadata_and_master_revision_use_current_candidate(job):
    import hashlib

    result = workflow.prepare(job['id'])
    folder = settings.ARTIFACTS / job['id'] / result['package']['version']
    assert PdfReader(folder / 'cv.pdf').metadata.author == settings.profile()['name']
    assert result['package']['quality']['master_sha256'] == hashlib.sha256(
        (settings.ROOT / 'career/master-cv.md').read_bytes()).hexdigest()


def test_two_page_editorial_preserves_page_order_and_package(job):
    brief = {"job_id": job["id"], "listing_hash": job["content_hash"],
             "headline": "Software Engineer", "summary": "Built a Python API for a sample catalog.",
             "summary_claim_ids": ["previous-api"], "layout": "two-page", "page_break_before": "Education"}
    result = workflow.prepare(job["id"], "software", ["previous-api"], brief)
    folder = settings.ARTIFACTS / job["id"] / result["package"]["version"]
    pages = PdfReader(folder / "cv.pdf").pages
    assert len(pages) == 2
    assert "EXPERIENCE" in pages[0].extract_text()
    assert "EDUCATION" in pages[1].extract_text()
    assert workflow.package_valid(store.get_job(job["id"]))
    with pytest.raises(ValueError, match="Page break"):
        workflow.validate_editorial({**brief, "page_break_before": "Nonexistent"}, job,
                                    settings.profile(), workflow.select_claims(job, "ai", ["previous-api"]))


def test_interview_likelihood_penalizes_years_seniority_and_finnish(job, monkeypatch):
    prefs = {**settings.preferences(), "experience_years": 3}
    monkeypatch.setattr(settings, "preferences", lambda: prefs)
    base = matching.assess(job)["interview"]["score"]
    hard = matching.assess({**job, "title": "Senior " + job["title"], "description": job["description"] + " 7+ years of experience required. Fluent Finnish is required."})["interview"]
    assert hard["years_requested"] == 7
    assert hard["score"] < base
    assert len(hard["reasons"]) == 3


def test_interview_likelihood_ignores_finnish_after_english_fluency(job):
    text = job["description"] + " Fluent in English. Finnish or another Nordic language is an advantage."
    assert "Finnish appears required: -20" not in matching.assess({**job, "description": text})["interview"]["reasons"]

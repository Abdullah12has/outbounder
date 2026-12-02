import json
import subprocess

import pytest

from jobsearch import discovery, matching, settings, workflow
from scripts.check_public import check, issues


def test_initialize_preserves_existing_candidate_data():
    path = settings.ROOT / "career/profile.json"
    path.write_text('{"name":"Candidate changed this"}')
    settings.initialize_workspace()
    assert json.loads(path.read_text())["name"] == "Candidate changed this"


@pytest.mark.parametrize("country,location,expected", [
    (None, "Remote, Canada", False),
    ("Canada", "Remote, Canada", True),
    ("Canada", "Remote, Germany", False),
    ("Canada", "Toronto, Canada", False),
])
def test_discovery_and_matching_share_remote_preferences(job, monkeypatch, country, location, expected):
    prefs = settings.preferences()
    prefs["remote_country"] = country
    monkeypatch.setattr(settings, "preferences", lambda: prefs)
    candidate = {**job, "location": location}
    assert discovery.relevant(candidate) is expected
    assert matching.assess(candidate)["target_location"] is expected


def test_claim_selection_is_bounded_and_excludes_private_claims(job, monkeypatch):
    claims = [{"id": f"claim-{i}", "experience_id": f"role-{i}", "status": "usable",
               "tags": ["Python"], "tracks": ["software"]} for i in range(20)]
    claims.insert(0, {**claims[0], "id": "private", "status": "private_reference_only"})
    monkeypatch.setattr(matching, "claims", lambda: claims)
    selected = workflow.select_claims(job, "software")
    assert len(selected) == 16
    assert all(c["status"] == "usable" for c in selected)


def test_privacy_check_flags_private_paths_and_accepts_examples():
    assert issues("career/profile.json", b'{}')
    assert issues("examples/profile.json", ("candidate@" + "personal.invalid").encode())
    assert issues("examples/a.txt", bytes([255]))
    assert not issues("examples/profile.json", b'{"email":"alex@example.com"}')


def test_privacy_check_catches_staged_secret_after_working_copy_is_clean(tmp_path):
    root = tmp_path / "publish"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    file = root / "README.md"
    file.write_text("candidate@" + "personal.invalid")
    subprocess.run(["git", "-C", str(root), "add", "README.md"], check=True)
    file.write_text("Clean working copy")
    failures, _ = check(root)
    assert any("(staged): non-example email" in failure for failure in failures)


def test_reuse_keeps_reviewed_latex_pdf_and_target_package(job):
    from pathlib import Path

    from jobsearch import store

    first = workflow.prepare(job["id"])
    source = first["package"]
    assert source["quality"]["pages"] == 1
    assert "cv.tex" in source["file_hashes"]
    target = store.upsert_job({**job, "company": "Example Studio", "url": "https://example.org/second"})
    digest = source["file_hashes"]["cv.pdf"]
    with pytest.raises(ValueError, match="does not match"):
        workflow.prepare(target["id"], reviewed=(job["id"], "wrong"))
    assert not store.get_job(target["id"])["package"]
    reused = workflow.prepare(target["id"], reviewed=(job["id"], digest))
    folder = Path(reused["folder"])
    assert (folder / "cv.pdf").read_bytes() == (Path(first["folder"]) / "cv.pdf").read_bytes()
    assert "Dear Example Studio" in (folder / "cover-letter.md").read_text()
    assert reused["package"]["cv_family_pdf_sha256"] == digest
    assert workflow.package_valid(store.get_job(target["id"]))

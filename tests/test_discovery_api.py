import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from jobsearch import discovery, store
from jobsearch.acquisition import FetchError, _assert_public_address, _validate_url
from jobsearch.app import app


def test_private_addresses_and_credentials_rejected():
    for value in ["127.0.0.1", "10.0.0.1", "169.254.169.254", "::1", "::ffff:127.0.0.1"]:
        with pytest.raises(FetchError):
            _assert_public_address(value)
    with pytest.raises(FetchError):
        _validate_url("https://user:password@example.org")


def test_linkedin_crawl_is_explicitly_disabled():
    with pytest.raises(ValueError, match="LinkedIn"):
        discovery.check_public_site("https://www.linkedin.com/jobs/view/123")


def test_greenhouse_preserves_full_description(monkeypatch):
    monkeypatch.setattr(
        discovery,
        "read_json",
        lambda url: {
            "jobs": [
                {
                    "title": "AI Engineer",
                    "absolute_url": "https://example.org/job/1",
                    "location": {"name": "Helsinki"},
                    "content": "<p>Build LLM systems.</p><p>Python required.</p>",
                }
            ]
        },
    )
    data = discovery.board_jobs({"provider": "greenhouse", "board": "test", "company": "Example"})
    assert "Python required." in data[0]["description"]


def test_jsonld_nested_graph_is_imported(monkeypatch):
    payload = {
        "@graph": [
            {
                "@type": "JobPosting",
                "title": "Software Engineer",
                "hiringOrganization": {"name": "Example"},
                "jobLocation": {"address": {"addressLocality": "Turku", "addressCountry": "FI"}},
                "description": "<p>Develop Python software and React applications. Build reliable APIs and work with production databases and cloud infrastructure.</p>",
            }
        ]
    }
    page = SimpleNamespace(json_ld=[json.dumps(payload)])
    monkeypatch.setattr(discovery, "fetch_page", lambda url: (page, SimpleNamespace(final_url=url)))
    j = discovery.import_url("https://example.org/jobs/1")
    assert j["company"] == "Example" and "Turku" in j["location"]


def test_source_failure_is_reported_and_never_marks_jobs_closed(job, monkeypatch):
    monkeypatch.setattr(discovery, "board_jobs", lambda source: (_ for _ in ()).throw(ValueError("rate_limited")))
    from jobsearch import settings

    monkeypatch.setattr(settings, "sources", lambda: {"boards": [{"id": "example", "provider": "greenhouse", "board": "example", "company": "Example", "enabled": True}]})
    result = discovery.discover()
    assert result["errors"] and not result["job_ids"]
    assert store.get_job(job["id"])["status"] == "discovered"


def test_api_rejects_cross_origin_changes_and_bad_host(job):
    with TestClient(app) as client:
        assert client.post("/api/jobs", json={}).status_code == 403
        token = client.get("/api/state").json()["token"]
        assert (
            client.post(
                "/api/jobs", headers={"X-Workspace-Token": token, "Origin": "https://evil.example"}, json={}
            ).status_code
            == 403
        )
        assert client.get("/api/state", headers={"Host": "evil.example"}).status_code == 403
        result = client.post(
            f"/api/jobs/{job['id']}/status", headers={"X-Workspace-Token": token}, json={"status": "shortlisted"}
        )
        assert result.status_code == 200 and result.json()["status"] == "shortlisted"


def test_api_does_not_serve_arbitrary_workspace_files(job):
    with TestClient(app) as client:
        assert client.get(f"/files/{job['id']}/research/.env").status_code == 400
        assert client.get("/").status_code == 200

import pytest

from jobsearch import settings, store


@pytest.fixture(autouse=True)
def isolated_workspace(tmp_path, monkeypatch):
    import shutil

    shutil.copytree(settings.ROOT / "examples", tmp_path / "examples")
    shutil.copytree(settings.ROOT / "jobsearch/static", tmp_path / "jobsearch/static")
    monkeypatch.setattr(settings, "ROOT", tmp_path)
    settings.initialize_workspace()
    monkeypatch.setattr(settings, "DATA", tmp_path / "data")
    monkeypatch.setattr(settings, "ARTIFACTS", tmp_path / "applications")
    store.init()


@pytest.fixture
def job():
    return store.upsert_job(
        {
            "company": "Example Software",
            "title": "AI Engineer",
            "location": "Example City",
            "url": "https://example.org/careers/ai-engineer",
            "source": "test-fixture",
            "description": "Build production Python and TypeScript applications with RAG and LLM agents. Work with PostgreSQL, React and Kubernetes. Evaluate retrieval quality and integrate customer systems.",
        }
    )

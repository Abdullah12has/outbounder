import json
import secrets
import threading
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import BackgroundTasks, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import discovery, knowledge, mail, matching, settings, store, workflow

TOKEN = secrets.token_urlsafe(32)
DISCOVERY_LOCK = threading.Lock()


@asynccontextmanager
async def lifespan(app):
    store.init()
    knowledge.index_documents()
    with store.connect() as db:
        db.execute("UPDATE runs SET status='interrupted',finished_at=? WHERE status='running'", (store.now(),))
    yield


app = FastAPI(title="Career workspace", lifespan=lifespan)


@app.middleware("http")
async def local_only(request: Request, call_next):
    host = request.headers.get("host", "").split(":")[0]
    if host not in {"127.0.0.1", "localhost", "testserver"}:
        return JSONResponse({"error": "This is a local-only workspace"}, status_code=403)
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        if origin and urlsplit(origin).netloc != request.headers.get("host"):
            return JSONResponse({"error": "Cross-origin changes are not allowed"}, status_code=403)
        if request.headers.get("x-workspace-token") != TOKEN:
            return JSONResponse({"error": "Refresh the workspace before making changes"}, status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'; object-src 'none'; base-uri 'self'"
    )
    return response


@app.exception_handler(ValueError)
async def value_error(request, exc):
    return JSONResponse({"error": str(exc)}, status_code=400)


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    # Avoid returning provider credentials, raw messages or filesystem traces to the UI.
    return JSONResponse(
        {"error": "Operation failed. Check the local server log and retry only read operations."}, status_code=500
    )


@app.get("/")
def index():
    return FileResponse(settings.ROOT / "jobsearch/static/index.html")


@app.get("/api/state")
def state():
    with store.connect() as db:
        runs = [dict(r) for r in db.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 8")]
        for r in runs:
            r["result"] = json.loads(r["result"])
    return {
        "jobs": store.jobs(),
        "profile": settings.profile(),
        "preferences": settings.preferences(),
        "sources": settings.sources(),
        "connections": mail.connection_status(),
        "runs": runs,
        "token": TOKEN,
        "claim_count": len(matching.claims()),
        "claim_problems": matching.validate_claims(),
    }


@app.get("/api/jobs/{job_id}")
def detail(job_id: str):
    job = store.get_job(job_id)
    with store.connect() as db:
        job["events"] = [dict(r) for r in db.execute("SELECT * FROM events WHERE job_id=? ORDER BY id DESC", (job_id,))]
        job["contacts"] = [dict(r) for r in db.execute("SELECT * FROM contacts WHERE job_id=?", (job_id,))]
        job["outreach"] = [
            dict(r)
            for r in db.execute(
                "SELECT o.*,c.email FROM outreach o JOIN contacts c ON c.id=o.contact_id WHERE o.job_id=?", (job_id,)
            )
        ]
        job["messages"] = [
            dict(r) for r in db.execute("SELECT * FROM messages WHERE job_id=? ORDER BY received_at DESC", (job_id,))
        ]
    job["package_valid"] = workflow.package_valid(job)
    job["transitions"] = sorted(store.TRANSITIONS[job["status"]])
    job["company_context"] = store.company_context(job_id)
    return job


class ImportJob(BaseModel):
    url: str
    company: str = ""
    title: str = ""
    location: str = ""
    description: str = ""
    source: str = "manual"


@app.post("/api/jobs")
def import_job(body: ImportJob):
    if body.description:
        return store.upsert_job(body.model_dump())
    return discovery.import_url(body.url, body.company or None, body.title or None, body.location or None)


class Prepare(BaseModel):
    track: str | None = None
    claim_ids: list[str] | None = None
    editorial: dict | None = None
    preview: bool = False


@app.post("/api/jobs/{job_id}/prepare")
def prepare(job_id: str, body: Prepare):
    return workflow.prepare(job_id, body.track, body.claim_ids, body.editorial, body.preview)


class Status(BaseModel):
    status: str
    receipt: str | None = None
    note: str = ""
    next_action_at: str | None = None
    acknowledge_existing_process: bool = False


@app.post("/api/jobs/{job_id}/status")
def status(job_id: str, body: Status):
    return store.transition(job_id, **body.model_dump())


class Research(BaseModel):
    url: str


@app.post("/api/jobs/{job_id}/research")
def research(job_id: str, body: Research):
    return discovery.research(job_id, body.url)


class Interview(BaseModel):
    when: str | None = None
    stage: str = "technical"
    interviewer: str | None = None
    round_number: int | None = Field(default=None, ge=0)


@app.post("/api/jobs/{job_id}/interview")
def interview(job_id: str, body: Interview):
    return workflow.interview_prep(job_id, **body.model_dump())


class Contact(BaseModel):
    name: str
    role: str
    address: str
    source_url: str
    quote: str


@app.post("/api/jobs/{job_id}/contacts")
def contact(job_id: str, body: Contact):
    return mail.contact(job_id, **body.model_dump())


@app.post("/api/contacts/{contact_id}/verify")
def verify(contact_id: str):
    return mail.verify_contact(contact_id)


class Draft(BaseModel):
    contact_id: str
    subject: str | None = None
    body: str | None = None


@app.post("/api/jobs/{job_id}/outreach")
def draft(job_id: str, body: Draft):
    return mail.draft(job_id, **body.model_dump())


class Approval(BaseModel):
    content_hash: str


@app.post("/api/outreach/{draft_id}/approve")
def approve(draft_id: str, body: Approval):
    return mail.approve(draft_id, body.content_hash)


@app.post("/api/outreach/{draft_id}/send")
def send(draft_id: str):
    return mail.send(draft_id)


class Response(BaseModel):
    message_id: str = Field(default_factory=lambda: secrets.token_hex(16))
    sender: str
    subject: str
    body: str
    received_at: str | None = None


@app.post("/api/jobs/{job_id}/messages")
def response(job_id: str, body: Response):
    return mail.ingest_message(job_id, **body.model_dump())


@app.post("/api/mail/sync")
def sync():
    return mail.sync_mail()


def run_discovery():
    try:
        discovery.discover()
    finally:
        DISCOVERY_LOCK.release()


@app.post("/api/discover")
def discover(background: BackgroundTasks):
    if not DISCOVERY_LOCK.acquire(blocking=False):
        raise ValueError("Discovery is already running")
    background.add_task(run_discovery)
    return {"status": "started"}


@app.get("/api/knowledge")
def search(q: str):
    return knowledge.search(q)


@app.get("/api/claims")
def claims():
    return matching.claims()


@app.get("/files/{job_id}/{version}/{name}")
def file(job_id: str, version: str, name: str):
    job = store.get_job(job_id)
    if version == "research" and name in {"company-research.json", "interview-prep.md"}:
        path = settings.ARTIFACTS / job_id / name
    elif job.get("package") and version == job["package"]["version"] and name in job["package"]["file_hashes"]:
        path = settings.ARTIFACTS / job_id / version / name
    else:
        raise ValueError("Artifact not found")
    if not path.is_file():
        raise ValueError("Artifact not found")
    return FileResponse(path, filename=name)


app.mount("/static", StaticFiles(directory=settings.ROOT / "jobsearch/static"), name="static")

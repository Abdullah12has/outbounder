import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from . import settings


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def canonical_url(value):
    p = urlsplit(value.strip())
    if p.scheme not in {"https", "http"} or not p.hostname or p.username or p.password:
        raise ValueError("A public http(s) URL is required")
    query = [
        (k, v)
        for k, v in parse_qsl(p.query)
        if not k.lower().startswith("utm_") and k not in {"source", "ref", "trk", "gh_src"}
    ]
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), urlencode(sorted(query)), ""))


def excluded(company, url=""):
    def compact(s):
        return re.sub(r"[^a-z0-9]", "", s.lower())

    prefs = settings.preferences()
    name = compact(company)
    return any(compact(x) in name for x in prefs["excluded_employers"]) or any(
        (urlsplit(url).hostname or "").lower().removeprefix("www.") == d for d in prefs["excluded_domains"]
    )


@contextmanager
def connect():
    settings.DATA.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(settings.DATA / "career.sqlite3", timeout=20)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


def init():
    with connect() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("""
        CREATE TABLE IF NOT EXISTS jobs (
          id TEXT PRIMARY KEY, company TEXT NOT NULL, title TEXT NOT NULL, location TEXT NOT NULL,
          url TEXT UNIQUE NOT NULL, description TEXT NOT NULL, source TEXT NOT NULL,
          first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, posted_at TEXT, deadline TEXT,
          status TEXT NOT NULL DEFAULT 'discovered', score INTEGER NOT NULL DEFAULT 0,
          fit TEXT NOT NULL DEFAULT '{}', content_hash TEXT NOT NULL, historical INTEGER NOT NULL DEFAULT 0,
          application_at TEXT, response_at TEXT, next_action_at TEXT, notes TEXT NOT NULL DEFAULT '',
          receipt TEXT, package TEXT, interview TEXT
        );
        CREATE TABLE IF NOT EXISTS events (
          id INTEGER PRIMARY KEY, job_id TEXT REFERENCES jobs(id), kind TEXT NOT NULL,
          body TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS contacts (
          id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs(id), name TEXT NOT NULL,
          role TEXT NOT NULL, email TEXT NOT NULL, source_url TEXT NOT NULL, quote TEXT NOT NULL,
          verified INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL,
          UNIQUE(job_id,email)
        );
        CREATE TABLE IF NOT EXISTS outreach (
          id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs(id), contact_id TEXT NOT NULL REFERENCES contacts(id),
          subject TEXT NOT NULL, body TEXT NOT NULL, content_hash TEXT NOT NULL,
          approved_hash TEXT, status TEXT NOT NULL DEFAULT 'draft', message_id TEXT,
          sent_at TEXT, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS messages (
          id TEXT PRIMARY KEY, job_id TEXT REFERENCES jobs(id), sender TEXT NOT NULL,
          subject TEXT NOT NULL, body TEXT NOT NULL, classification TEXT NOT NULL, received_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS suppressions (email TEXT PRIMARY KEY, reason TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS runs (
          id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, finished_at TEXT,
          status TEXT NOT NULL, result TEXT NOT NULL DEFAULT '{}'
        );
        CREATE TABLE IF NOT EXISTS documents (
          path TEXT PRIMARY KEY, content_hash TEXT NOT NULL, content TEXT NOT NULL, indexed_at TEXT NOT NULL
        );
        """)


def event(db, job_id, kind, body):
    db.execute(
        "INSERT INTO events(job_id,kind,body,created_at) VALUES(?,?,?,?)", (job_id, kind, json.dumps(body), now())
    )


def decode(row):
    if row is None:
        raise ValueError("Job not found")
    out = dict(row)
    for key in ("fit", "package", "interview"):
        if key in out and out[key]:
            out[key] = json.loads(out[key])
    return out


def get_job(job_id):
    with connect() as db:
        return decode(db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone())


def jobs():
    with connect() as db:
        rows = [decode(x) for x in db.execute("SELECT * FROM jobs ORDER BY score DESC, first_seen DESC")]
    return sorted(rows, key=lambda j: (j.get("fit") or {}).get("interview", {}).get("score", j["score"]), reverse=True)


def upsert_job(raw):
    from .matching import assess

    company, title = str(raw.get("company", "")).strip(), str(raw.get("title", "")).strip()
    if not company or not title:
        raise ValueError("Company and title are required")
    url = canonical_url(raw["url"])
    if excluded(company, url):
        raise ValueError("Employer excluded by your preferences")
    description = str(raw.get("description", "")).strip()
    if len(description) < 80:
        raise ValueError("Import the full job description (at least 80 characters)")
    job_id = digest(url)[:16]
    content_hash = digest([company, title, raw.get("location", ""), description])
    fit = assess({**raw, "company": company, "title": title, "description": description})
    with connect() as db:
        old = db.execute("SELECT * FROM jobs WHERE url=?", (url,)).fetchone()
        if old:
            job_id = old["id"]
            db.execute(
                "UPDATE jobs SET title=?, location=?, description=?, last_seen=?, deadline=?, posted_at=?, score=?, fit=?, content_hash=?, historical=? WHERE id=?",
                (
                    title,
                    raw.get("location", ""),
                    description,
                    now(),
                    raw.get("deadline"),
                    raw.get("posted_at"),
                    fit["score"],
                    json.dumps(fit),
                    content_hash,
                    int(bool(raw.get("historical", False))),
                    job_id,
                ),
            )
            if old["content_hash"] != content_hash:
                event(db, job_id, "listing_changed", {"previous_hash": old["content_hash"], "new_hash": content_hash})
        else:
            db.execute(
                "INSERT INTO jobs(id,company,title,location,url,description,source,first_seen,last_seen,posted_at,deadline,score,fit,content_hash,historical) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    job_id,
                    company,
                    title,
                    raw.get("location", ""),
                    url,
                    description,
                    raw.get("source", "manual"),
                    now(),
                    now(),
                    raw.get("posted_at"),
                    raw.get("deadline"),
                    fit["score"],
                    json.dumps(fit),
                    content_hash,
                    int(bool(raw.get("historical", False))),
                ),
            )
            event(db, job_id, "discovered", {"source": raw.get("source", "manual"), "url": url})
    return get_job(job_id)


TRANSITIONS = {
    "discovered": {"shortlisted", "rejected", "withdrawn", "closed"},
    "shortlisted": {"prepared", "rejected", "withdrawn", "closed"},
    "prepared": {"applying", "applied", "withdrawn", "closed"},
    "applying": {"applied", "submission_uncertain", "prepared"},
    "submission_uncertain": {"applied", "prepared"},
    "applied": {"responded", "interview", "rejected", "withdrawn", "closed", "offer"},
    "responded": {"interview", "rejected", "withdrawn", "offer", "closed"},
    "interview": {"interview", "offer", "rejected", "withdrawn"},
    "offer": {"accepted", "declined", "withdrawn"},
    "rejected": set(),
    "withdrawn": set(),
    "closed": set(),
    "accepted": set(),
    "declined": set(),
}


def company_context(job_id):
    job = get_job(job_id)
    return [
        {k: other[k] for k in ["id", "title", "status", "application_at"]}
        for other in jobs()
        if other["id"] != job_id
        and other["company"].casefold() == job["company"].casefold()
        and other["status"] in {"applied", "responded", "interview", "offer", "accepted"}
    ]


def transition(job_id, status, receipt=None, note="", next_action_at=None, acknowledge_existing_process=False):
    from .workflow import business_days_from_now, package_valid

    with connect() as db:
        job = decode(db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone())
        if status not in TRANSITIONS.get(job["status"], set()):
            raise ValueError(f"Cannot move {job['status']} to {status}")
        if status in {"applying", "applied"}:
            if excluded(job["company"], job["url"]):
                raise ValueError("Employer excluded")
            if job["status"] != "submission_uncertain" and not package_valid(job):
                raise ValueError("Prepare a current application package first")
            if job["historical"]:
                raise ValueError("Reimport a current live listing before applying")
            warm = db.execute(
                "SELECT id,title,status FROM jobs WHERE lower(company)=lower(?) AND id<>? AND status IN ('interview','offer','accepted')",
                (job["company"], job_id),
            ).fetchall()
            if warm and not acknowledge_existing_process and job["status"] != "submission_uncertain":
                raise ValueError(
                    "An interview or offer is active at this company. Review that process before applying to another role; record an explicit acknowledgement if intentional."
                )
            from .matching import assess

            if "Application deadline has passed." in assess(job)["flags"] and job["status"] != "submission_uncertain":
                raise ValueError("The application deadline has passed; verify a current opening")
        if status == "applied" and not (receipt or "").strip():
            raise ValueError("A confirmation URL, email ID or screenshot path is required")
        if next_action_at:
            datetime.fromisoformat(next_action_at)
        if status == "applied":
            next_action_at = next_action_at or business_days_from_now(settings.preferences()["followup_business_days"])
        db.execute(
            "UPDATE jobs SET status=?,receipt=COALESCE(?,receipt), notes=CASE WHEN ?='' THEN notes ELSE ? END,next_action_at=?,application_at=CASE WHEN ?='applied' THEN ? ELSE application_at END,response_at=CASE WHEN ? IN ('responded','interview','offer','rejected') AND application_at IS NOT NULL THEN ? ELSE response_at END WHERE id=?",
            (status, receipt, note, note, next_action_at, status, now(), status, now(), job_id),
        )
        event(
            db,
            job_id,
            "status_changed",
            {
                "from": job["status"],
                "to": status,
                "receipt": receipt,
                "note": note,
                "acknowledge_existing_process": acknowledge_existing_process,
            },
        )
    if status == "interview":
        from .workflow import interview_prep

        interview_prep(job_id)
    return get_job(job_id)

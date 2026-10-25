import json
import time
from dataclasses import asdict
from urllib.parse import quote, urlsplit, urlunsplit

from . import settings, store
from .acquisition import USER_AGENT, _load_robots, _PageExtractor, fetch_public_url, research_website
from .matching import contains


def html_text(value):
    p = _PageExtractor("https://example.org")
    p.feed(value or "")
    return p.text


def read_json(url):
    result = fetch_public_url(url, timeout=12, overall_timeout=25)
    if result.status != 200 or result.truncated:
        raise ValueError(f"Source returned HTTP {result.status} or an incomplete body")
    return json.loads(result.text or result.body)


def board_jobs(source):
    provider, board = source["provider"], quote(source["board"], safe="")
    if provider == "greenhouse":
        data = read_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true")
        return [
            {
                "company": source["company"],
                "title": j["title"],
                "url": j["absolute_url"],
                "location": j.get("location", {}).get("name", ""),
                "description": html_text(j.get("content", "")),
                "posted_at": j.get("first_published"),
                "source": f"greenhouse:{board}",
            }
            for j in data.get("jobs", [])
        ]
    if provider == "lever":
        host = "api.eu.lever.co" if source.get("region") == "eu" else "api.lever.co"
        data = read_json(f"https://{host}/v0/postings/{board}?mode=json")
        return [
            {
                "company": source["company"],
                "title": j["text"],
                "url": j["hostedUrl"],
                "location": j.get("categories", {}).get("location", ""),
                "description": html_text(
                    j.get("description", "")
                    + " "
                    + " ".join(x.get("text", "") + " " + x.get("content", "") for x in j.get("lists", []))
                    + " "
                    + j.get("additional", "")
                ),
                "source": f"lever:{board}",
            }
            for j in data
        ]
    if provider == "ashby":
        data = read_json(f"https://api.ashbyhq.com/posting-api/job-board/{board}")
        return [
            {
                "company": source["company"],
                "title": j["title"],
                "url": j["jobUrl"],
                "location": "; ".join(
                    [j.get("location", "")] + [x.get("location", "") for x in j.get("secondaryLocations", [])]
                )
                + (" Remote" if j.get("isRemote") else ""),
                "description": j.get("descriptionPlain") or html_text(j.get("descriptionHtml", "")),
                "posted_at": j.get("publishedAt"),
                "source": f"ashby:{board}",
            }
            for j in data.get("jobs", [])
            if j.get("isListed", True)
        ]
    raise ValueError("Unsupported board provider")


def job_postings(node):
    if isinstance(node, list):
        for item in node:
            yield from job_postings(item)
    elif isinstance(node, dict):
        typ = node.get("@type", [])
        if typ == "JobPosting" or isinstance(typ, list) and "JobPosting" in typ:
            yield node
        for item in node.values():
            if isinstance(item, (dict, list)):
                yield from job_postings(item)


def location_text(value):
    if isinstance(value, list):
        return "; ".join(location_text(x) for x in value)
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        if "address" in value:
            return location_text(value["address"])
        return ", ".join(
            str(value[k]) for k in ["addressLocality", "addressRegion", "addressCountry", "name"] if value.get(k)
        )
    return ""


def check_public_site(url):
    host = (urlsplit(url).hostname or "").lower()
    if host == "linkedin.com" or host.endswith(".linkedin.com"):
        raise ValueError(
            "Import LinkedIn job text or follow the employer's application URL; automated LinkedIn crawling is disabled"
        )
    if store.excluded("", url):
        raise ValueError("Employer domain excluded")


def fetch_page(url):
    check_public_site(url)

    def allowed(target):
        check_public_site(target)
        p = urlsplit(target)
        origin = urlunsplit((p.scheme, p.netloc, "", "", ""))
        robots, error = _load_robots(origin, 10)
        if robots is None or not robots.can_fetch(USER_AGENT, target):
            raise ValueError(error or "Website disallows automated fetching of this URL")

    allowed(url)
    result = fetch_public_url(url, before_redirect=allowed)
    if result.status != 200 or result.truncated:
        raise ValueError(f"Listing unavailable or incomplete (HTTP {result.status})")
    p = _PageExtractor(result.final_url)
    p.feed(result.text or "")
    return p, result


def import_url(url, company=None, title=None, location=None):
    p, result = fetch_page(url)
    found = []
    for raw in p.json_ld:
        try:
            found.extend(job_postings(json.loads(raw)))
        except (ValueError, TypeError):
            continue
    if len(found) > 1:
        raise ValueError("This page contains multiple jobs. Import an individual job URL.")
    if found:
        j = found[0]
        org = j.get("hiringOrganization", {})
        loc = location_text(j.get("jobLocation"))
        if j.get("jobLocationType") == "TELECOMMUTE":
            loc += " Remote " + location_text(j.get("applicantLocationRequirements"))
        return store.upsert_job(
            {
                "company": company or (org.get("name", "") if isinstance(org, dict) else str(org)),
                "title": title or j.get("title", ""),
                "url": result.final_url,
                "location": location or loc,
                "description": html_text(j.get("description", "")),
                "source": "jobposting-jsonld",
                "posted_at": j.get("datePosted"),
                "deadline": j.get("validThrough"),
            }
        )
    if not company or not title:
        raise ValueError(
            "No structured JobPosting found. Supply company, title and location, or paste the job description."
        )
    return store.upsert_job(
        {
            "company": company,
            "title": title,
            "location": location or "",
            "url": result.final_url,
            "description": p.text,
            "source": "career-page",
        }
    )


def relevant(job):
    prefs = settings.preferences()
    if store.excluded(job["company"], job["url"]):
        return False
    location = job.get("location", "")
    return any(contains(job["title"], t) for t in prefs["role_terms"]) and (
        any(contains(location, c) for c in prefs["cities"])
        or bool(prefs.get("remote_country"))
        and contains(location, prefs["remote_country"])
        and contains(location, "remote")
    )


def discover(only=None):
    imported, errors, checked = [], [], []
    with store.connect() as db:
        cursor = db.execute("INSERT INTO runs(started_at,status) VALUES(?,?)", (store.now(), "running"))
        run_id = cursor.lastrowid
    try:
        for source in settings.sources()["boards"]:
            if not source.get("enabled", True) or only and source["id"] != only:
                continue
            if store.excluded(source["company"]):
                continue
            try:
                items = board_jobs(source)
                matched = [j for j in items if relevant(j)]
                for item in matched:
                    imported.append(store.upsert_job(item)["id"])
                checked.append({"source": source["id"], "available": len(items), "matched": len(matched)})
            except Exception as e:
                errors.append({"source": source["id"], "error": str(e)[:250]})
            time.sleep(0.4)
        result = {"job_ids": list(dict.fromkeys(imported)), "checked": checked, "errors": errors}
        with store.connect() as db:
            db.execute(
                "UPDATE runs SET finished_at=?,status=?,result=? WHERE id=?",
                (store.now(), "partial" if errors else "complete", json.dumps(result), run_id),
            )
        return result
    except BaseException:
        with store.connect() as db:
            db.execute("UPDATE runs SET finished_at=?,status=? WHERE id=?", (store.now(), "interrupted", run_id))
        raise


def research(job_id, url):
    job = store.get_job(job_id)
    if store.excluded(job["company"], job["url"]):
        raise ValueError("Employer excluded")
    check_public_site(url)
    data = asdict(
        research_website(
            url,
            max_pages=settings.preferences()["max_discovery_pages"],
            text_excerpt_limit=9000,
            before_fetch=lambda: time.sleep(0.5),
        )
    )
    folder = settings.ARTIFACTS / job_id
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "company-research.json").write_text(json.dumps(data, indent=2))
    with store.connect() as db:
        store.event(
            db, job_id, "company_researched", {"url": url, "pages": data["pages_fetched"], "errors": data["errors"]}
        )
    return data

import json
import re
from datetime import datetime, timezone

from . import settings


def claims():
    return json.loads((settings.ROOT / "career/claims.json").read_text())


def contains(text, term):
    return re.search(r"(?<![\w])" + re.escape(term.lower()) + r"(?![\w])", text.lower()) is not None


def track_for(title, description=""):
    text = title.lower()
    if any(x in text for x in ["forward", "fde", "solutions engineer"]):
        return "fde"
    if any(x in text for x in ["machine learning", "computer vision", "research", "ml engineer", "data scientist"]):
        return "ml"
    if any(contains(text, x) for x in ["ai", "llm", "generative", "tekoäly"]):
        return "ai"
    return "software"


def claim_score(claim, text, track):
    hits = [t for t in claim["tags"] if contains(text, t)]
    return len(hits) * 3 + (4 if track in claim["tracks"] else 0), hits


def assess(job):
    prefs = settings.preferences()
    title, location = job["title"], job.get("location", "")
    text = title + "\n" + job.get("description", "")
    track = track_for(title)
    city_hits = [c for c in prefs["cities"] if contains(location, c)]
    remote_country = prefs.get("remote_country")
    remote = bool(remote_country and contains(location, remote_country) and contains(location, "remote"))
    role_hits = [t for t in prefs["role_terms"] if contains(title, t)]
    ranked = sorted(
        [(c, *claim_score(c, text, track)) for c in claims() if c["status"] == "usable"],
        key=lambda x: x[1],
        reverse=True,
    )
    matched_tags = sorted(set(t for _, _, hits in ranked for t in hits))
    evidenced_skills = {t for group in settings.profile().get("skill_evidence", []) for t in group["skills"]}
    matched_tags = sorted(set(matched_tags) | {t for t in evidenced_skills if contains(text, t)})
    known_tags = sorted({t for c in claims() for t in c["tags"]} | evidenced_skills)
    # Missing evidence is not proof the candidate lacks a skill; it is a review queue.
    vocabulary = known_tags + [
        "Go",
        "Golang",
        "Java",
        "Scala",
        "Kotlin",
        "Swift",
        "Android",
        "iOS",
        "Ruby",
        "PHP",
        "C++",
        "Rust",
        "TensorFlow",
        "PyTorch",
        "JAX",
        "Spark",
        "Kafka",
        "Terraform",
        "Azure",
        "GCP",
        "Databricks",
        "Snowflake",
        "LangChain",
        "LangGraph",
        "MLOps",
        "statistics",
        "A/B testing",
        "reinforcement learning",
        "training",
        "inference",
        "Node.js",
    ]
    requested = sorted({t for t in vocabulary if contains(text, t)})
    technical_matches = [t for t in requested if t in matched_tags]
    gaps = [t for t in requested if t not in matched_tags]
    coverage = len(technical_matches) / max(len(requested), 1)
    score = min(
        100,
        (20 if city_hits or remote else 0)
        + (15 if role_hits else 0)
        + round(45 * coverage)
        + min(20, len(technical_matches) * 2),
    )
    flags = []
    if not city_hits and not remote:
        flags.append("Location needs review: target city or configured remote-country eligibility is not explicit.")
    if not role_hits:
        flags.append("Title is outside configured technical role terms.")
    if re.search(
        r"(?:fluen\w*|native|excellent|professional).{0,35}finnish|finnish.{0,35}(?:required|mandatory|prefer\w*)|sujuva.{0,15}suom",
        text,
        re.I,
    ):
        flags.append(
            "Finnish-language wording detected; check whether it is required or preferred. Candidate proficiency is unknown."
        )
    if re.search(r"security clearance|security screening|supo|citizenship", text, re.I):
        flags.append("Security screening/citizenship wording requires review; no eligibility is assumed.")
    if re.search(r"sponsor|work permit|right to work|work authori", text, re.I):
        flags.append("Work authorization/sponsorship question requires a confirmed answer.")
    if job.get("deadline"):
        try:
            d = datetime.fromisoformat(job["deadline"].replace("Z", "+00:00"))
            if d.tzinfo is None:
                from zoneinfo import ZoneInfo

                d = d.replace(tzinfo=ZoneInfo(prefs["timezone"]))
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", job["deadline"]):
                d = d.replace(hour=23, minute=59, second=59, microsecond=999999)
            if d < datetime.now(timezone.utc):
                flags.append("Application deadline has passed.")
        except ValueError:
            flags.append("Deadline could not be parsed; inspect the listing.")
    result = {
        "score": score,
        "track": track,
        "target_location": bool(city_hits or remote),
        "target_role": bool(role_hits),
        "matched_skills": matched_tags,
        "skills_to_verify": gaps,
        "recognized_job_skills": requested,
        "flags": flags,
        "claim_ids": [c["id"] for c, s, h in ranked if s > 0],
        "method": "20 location + 15 title + 45 supported share of recognized skills + up to 20 evidence breadth. Heuristic, not an ATS score; missing evidence needs review.",
        "known_vocabulary": known_tags,
    }
    result["interview"] = interview_likelihood(job, result)
    return result


MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def experience_years():
    override = settings.preferences().get("experience_years")
    if override is not None:
        return float(override)
    now = datetime.now()
    months = set()
    for role in settings.profile().get("experience", []):
        dates = role.get("dates", "")
        found = re.findall(r"(?:([A-Za-z]{3})[a-z]*\.?\s+)?(\d{4})", dates)
        if not found:
            continue
        start = int(found[0][1]) * 12 + MONTHS.get(found[0][0].lower(), 1)
        if len(found) > 1:
            stop = int(found[1][1]) * 12 + MONTHS.get(found[1][0].lower(), 12)
        elif re.search(r"present|current|now", dates, re.I):
            stop = now.year * 12 + now.month
        else:
            stop = start
        months.update(range(start, stop + 1))
    return round(len(months) / 12, 1)


def interview_likelihood(job, fit):
    text = job["title"] + "\n" + job.get("description", "")
    have = experience_years()
    asked = [
        int(n)
        for n in re.findall(
            r"(\d{1,2})\s*\+?\s*(?:(?:-|to|–)\s*\d{1,2}\s*)?\+?\s*years?(?:['’]s?)?\s+(?:of\s+)?(?:[\w/+.-]+\s+){0,5}?(?:experience|kokemus)",
            text,
            re.I,
        )
        if 0 < int(n) <= 20
    ]
    need = min(asked, default=0)
    score, reasons = fit["score"], []
    if need > have:
        penalty = min(30, round((need - have) * 8))
        score -= penalty
        reasons.append(f"asks {need}+ years, candidate has {have}: -{penalty}")
    if re.search(r"\b(senior|lead|principal|staff|head|architect)\b", job["title"], re.I) and have < 5:
        score -= 10
        reasons.append(f"senior-level title with {have} years: -10")
    if re.search(
        r"(?:fluen\w*|native|excellent)[^.]{0,35}finnish|finnish[^.]{0,35}(?:required|mandatory|must)|sujuva.{0,15}suom",
        text,
        re.I,
    ):
        score -= 20
        reasons.append("Finnish appears required: -20")
    if re.search(r"security clearance|security screening|supo", text, re.I):
        score -= 5
        reasons.append("security screening: -5")
    if "Application deadline has passed." in fit["flags"]:
        score = 0
        reasons.append("deadline passed")
    return {
        "score": max(0, min(100, score)),
        "experience_years": have,
        "years_requested": need,
        "reasons": reasons,
        "method": "Fit score minus penalties for requested years above the candidate's, senior titles under 5 years, required Finnish and security screening. Heuristic ranking for application order, not a prediction.",
    }


def validate_claims():
    problems = []
    ids = set()
    for c in claims():
        if c["id"] in ids:
            problems.append(f"Duplicate claim: {c['id']}")
        ids.add(c["id"])
        path = (settings.ROOT / c["source"]).resolve()
        if not path.is_relative_to(settings.ROOT) or not path.is_file():
            problems.append(f"Missing source for {c['id']}")
        elif any(q not in path.read_text() for q in [c["quote"], *c.get("support_quotes", [])]):
            problems.append(f"Evidence quote no longer matches: {c['id']}")
    for exp in settings.profile()["experience"]:
        if exp.get("context"):
            path = (settings.ROOT / exp.get("context_source", "")).resolve()
            if (
                not path.is_relative_to(settings.ROOT) or not path.is_file()
                or not exp.get("context_quote") or exp["context_quote"] not in path.read_text()
            ):
                problems.append(f"Role context evidence no longer matches: {exp['id']}")
    for group in settings.profile().get("skill_evidence", []):
        path = (settings.ROOT / group["source"]).resolve()
        if not path.is_relative_to(settings.ROOT) or not path.is_file() or group["quote"] not in path.read_text():
            problems.append(f"Skill evidence no longer matches: {group['skills']}")
    return problems

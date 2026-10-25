import json

from . import settings, store, workflow

PROFILE_KEYS = {
    "name",
    "email",
    "phone",
    "location",
    "linkedin",
    "github",
    "work_authorization",
    "requires_sponsorship",
    "finnish_proficiency",
    "notice_period",
    "salary_expectation",
}


def save_plan(job_id, fields):
    """Turn an observed form into a persistent answer map without guessing required facts."""
    job = store.get_job(job_id)
    if not workflow.package_valid(job):
        raise ValueError("Prepare a current package before mapping an application form")
    if not isinstance(fields, list) or not fields:
        raise ValueError("Supply the fields actually observed on the application page")
    profile = settings.profile()
    mapped = []
    for field in fields:
        if not isinstance(field, dict) or not field.get("label"):
            raise ValueError("Each form field needs its observed label")
        key = field.get("profile_key")
        if key and key not in PROFILE_KEYS:
            raise ValueError("Unknown candidate-profile key")
        answer = profile.get(key) if key else field.get("answer")
        source = f"career/profile.json:{key}" if key and answer is not None else field.get("source")
        if not key and answer is not None and source != "candidate-confirmed":
            raise ValueError("Custom answers must be explicitly candidate-confirmed, not inferred")
        mapped.append(
            {
                "label": str(field["label"]),
                "required": bool(field.get("required", False)),
                "type": field.get("type", "text"),
                "profile_key": key,
                "answer": answer,
                "source": source,
            }
        )
    missing = [f["label"] for f in mapped if f["required"] and (f["answer"] is None or f["answer"] == "")]
    plan = {
        "job_id": job_id,
        "application_url": job["url"],
        "package_version": job["package"]["version"],
        "observed_at": store.now(),
        "fields": mapped,
        "unanswered_required": missing,
        "note": "An answer map, not a submission receipt. Uploads and legal declarations follow the live browser workflow.",
    }
    folder = settings.ARTIFACTS / job_id
    (folder / "form-plan.json").write_text(json.dumps(plan, indent=2))
    with store.connect() as db:
        store.event(
            db,
            job_id,
            "form_mapped",
            {"fields": len(fields), "unanswered_required": missing, "package_version": plan["package_version"]},
        )
    return plan

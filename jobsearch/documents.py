import hashlib
import html
import shutil
import subprocess
from pathlib import Path

from pypdf import PdfReader

from . import settings


def latex_escape(text):
    text = text.replace("–", "-").replace("—", " - ").replace("’", "'").replace("“", '"').replace("”", '"')
    replacements = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
                    "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(replacements.get(c, c) for c in text)


def write_reference_pdf(folder, blocks, editorial=None):
    """Render reviewed blocks in the user's reference layout; retain source and master revision."""
    template = (settings.ROOT / "examples/templates/catalog-cv.tex").read_text()
    preamble = template.split(r"\begin{document}", 1)[0]
    name = latex_escape(settings.profile()["name"])
    preamble = preamble.replace("pdftitle={Example CV},pdfauthor={Example Candidate}",
                                "pdftitle={CV},pdfauthor={" + name + "}")
    editorial = editorial or {}
    two_page = editorial.get("layout") == "two-page"
    if two_page:
        preamble += r"\geometry{left=42pt,right=42pt,top=36pt,bottom=36pt}" + "\n"
        preamble += r"\setlist[itemize]{itemsep=4pt,topsep=3pt}" + "\n"
        preamble += r"\pagestyle{plain}" + "\n"
    master_hash = hashlib.sha256((settings.ROOT / "career/master-cv.md").read_bytes()).hexdigest()
    lines = [f"% Master reference SHA256: {master_hash}", preamble, r"\begin{document}",
             r"\fontsize{11}{14}\selectfont" if two_page else r"\fontsize{10}{12}\selectfont"]
    in_list = False
    for kind, text in blocks:
        if kind != "bullet" and in_list:
            lines.append(r"\end{itemize}")
            in_list = False
        escaped = latex_escape(text)
        if kind == "name":
            lines.append(r"{\centering\Large\bfseries " + escaped + r"\par}\vspace{4pt}")
        elif kind in {"headline", "contact"}:
            if kind == "contact" and text.startswith("https://"):
                escaped = r"\enspace | \enspace".join(r"\href{" + latex_escape(url) + "}{" + latex_escape(url.removeprefix("https://").rstrip("/")) + "}" for url in text.split(" | "))
            elif kind == "contact":
                email = settings.profile()["email"]
                escaped = escaped.replace(latex_escape(email), r"\href{mailto:" + latex_escape(email) + "}{" + latex_escape(email) + "}")
            lines.append(r"{\centering\fontsize{10}{12}\selectfont " + escaped + r"\par}")
        elif kind == "heading":
            if text == editorial.get("page_break_before"):
                lines.append(r"\newpage")
            lines.append(r"\cvsection{" + escaped + "}")
        elif kind == "role":
            if " | " in text:
                title, dates = text.rsplit(" | ", 1)
                lines.append(r"\par\addvspace{3pt}\Needspace{30pt}\textbf{" + latex_escape(title) + r"}\hfill\textit{" + latex_escape(dates) + r"}\par")
            else:
                lines.append(r"\cvproject{" + escaped + "}")
        elif kind == "bullet":
            if not in_list:
                lines.append(r"\begin{itemize}")
                in_list = True
            lines.append(r"\item " + latex_escape(text.removeprefix("- ")))
        elif kind == "context":
            lines.append(r"\textit{" + escaped + r"}\par")
        else:
            lines.append(escaped + r"\par")
    if in_list:
        lines.append(r"\end{itemize}")
    lines.append(r"\end{document}")
    (folder / "cv.tex").write_text("\n".join(lines) + "\n")
    compiler = shutil.which("pdflatex") or "/Library/TeX/texbin/pdflatex"
    if not Path(compiler).is_file():
        raise ValueError("Install TeX Live or MacTeX with pdflatex to prepare a CV")
    result = subprocess.run([compiler, "-interaction=nonstopmode", "-halt-on-error", "-no-shell-escape", "cv.tex"],
                            cwd=folder, capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise ValueError("Reference CV compilation failed; inspect cv.log: " + result.stdout[-2000:])
    log = (folder / "cv.log").read_text()
    if "Overfull" in log:
        raise ValueError("Reference CV has overflowing content; inspect cv.log before use")
    reader = PdfReader(str(folder / "cv.pdf"))
    if not two_page and len(reader.pages) != 1:
        raise ValueError("Default CV must fit one page. Shorten the brief or explicitly select two-page layout.")
    if two_page and len(reader.pages) != 2:
        raise ValueError("Two-page CV must render to exactly two pages; revise content or page break")
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    return {"pages": len(reader.pages), "extractable_text": text, "warnings": [],
            "layout": "reference-latin-modern-two-page" if two_page else "reference-latin-modern", "master_sha256": master_hash}


def write_cv(folder, profile, selected, track, editorial=None):
    editorial = editorial or {}
    blocks = [
        ("name", profile["name"]),
        ("headline", editorial.get("headline", profile["tracks"][track]["headline"])),
        ("contact", f"{profile['location']} | {profile['email']} | {profile['phone']}"),
        ("contact", f"{profile['linkedin']} | {profile['github']}"),
        ("heading", "Profile"),
        ("body", editorial.get("summary", profile["tracks"][track]["summary"])),
    ]
    experience_blocks = []
    sections = editorial.get("experience_sections", [{"title": "Experience", "ids": [e["id"] for e in profile["experience"]]}])
    for section in sections:
        entries = []
        for exp_id in section["ids"]:
            exp = next(e for e in profile["experience"] if e["id"] == exp_id)
            bullets = [c for c in selected if c["experience_id"] == exp_id]
            entries.append(("role", f"{exp['title']}, {exp['company']} | {exp['dates']}"))
            if exp.get("context") and exp_id not in editorial.get("omit_context_ids", []):
                entries.append(("context", exp["context"]))
            entries.extend(("bullet", "- " + c["bullet"]) for c in bullets)
        if entries:
            experience_blocks.extend([("heading", section["title"]), *entries])
    project_blocks = []
    projects = [c for c in selected if c["experience_id"] == "project"]
    if projects:
        project_blocks.append(("heading", "Selected research and projects"))
        for title in dict.fromkeys(c.get("project_title", "Research project") for c in projects):
            project_blocks.append(("role", title))
            project_blocks.extend(
                ("bullet", "- " + c["bullet"])
                for c in projects if c.get("project_title", "Research project") == title
            )
    blocks.extend(project_blocks + experience_blocks if editorial.get("projects_first") else experience_blocks + project_blocks)
    blocks.append(("heading", "Education"))
    for e in profile.get("cv_education", profile["education"]):
        date_suffix = f" | {e['dates']}" if e.get("dates") else ""
        blocks.append(("body", f"{e['qualification']}, {e['institution']}{date_suffix}"))
    skill_order = {
        "ai": [
            "Python",
            "TypeScript",
            "LLM",
            "RAG",
            "GraphRAG",
            "agents",
            "embeddings",
            "FastAPI",
            "PostgreSQL",
            "Docker",
            "Kubernetes",
            "AWS",
            "PyTorch",
            "FAISS",
            "React",
        ],
        "ml": [
            "Python",
            "PyTorch",
            "DeepSpeed",
            "C++",
            "Gaussian Splatting",
            "computer vision",
            "federated inference",
            "VLA",
            "VLM",
            "LLM",
            "FAISS",
            "Docker",
            "Kubernetes",
            "AWS",
            "SQL",
        ],
        "software": [
            "Python",
            "TypeScript",
            "JavaScript",
            "SQL",
            "React",
            "Next.js",
            "FastAPI",
            "PostgreSQL",
            "Redis",
            "Docker",
            "Kubernetes",
            "AWS",
            "OIDC",
            "SCIM",
            "CI/CD",
        ],
        "fde": [
            "Python",
            "TypeScript",
            "React",
            "Next.js",
            "FastAPI",
            "PostgreSQL",
            "OIDC",
            "SCIM",
            "Docker",
            "Kubernetes",
            "AWS",
            "gRPC",
            "WebSockets",
            "RAG",
            "LLM",
        ],
    }
    supported = {t for c in selected for t in c["tags"]} | {
        s for g in profile.get("skill_evidence", []) for s in g["skills"]
    }
    skills = editorial.get("skills", [s for s in skill_order[track] if s in supported])
    skill_blocks = [("heading", "Technical skills"), ("body", ", ".join(skills))]
    if editorial.get("skills"):
        blocks[6:6] = skill_blocks
    else:
        blocks.extend(skill_blocks)
    markdown = "\n\n".join(
        ("# " if kind == "name" else "## " if kind == "heading" else "### " if kind == "role" else "") + text
        for kind, text in blocks
    )
    (folder / "cv.md").write_text(markdown + "\n")
    (folder / "cv.txt").write_text("\n\n".join(text for _, text in blocks) + "\n")
    html_blocks = []
    for kind, text in blocks:
        tag = {"name": "h1", "heading": "h2", "role": "h3"}.get(kind, "p")
        content = html.escape(text)
        if kind == "role" and " | " in text:
            title, dates = text.rsplit(" | ", 1)
            content = f'<span>{html.escape(title)}</span><span class="date">{html.escape(dates)}</span>'
        html_blocks.append(f'<{tag} class="{kind}">{content}</{tag}>')
    body = "\n".join(html_blocks)
    (folder / "cv.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>CV</title><style>body{max-width:760px;margin:40px auto;font:16px/1.3 "Times New Roman",serif;color:#000}h1{font-size:28px;text-align:center;margin-bottom:4px}h2{font-size:16px;text-transform:uppercase;border-bottom:1px solid #333;padding-bottom:3px}h3{font-size:16px;display:flex;justify-content:space-between;gap:12px}.date{font-size:14px;font-style:italic;font-weight:normal;white-space:nowrap}.headline,.contact{text-align:center;margin:4px 0}.headline{font-style:italic}.contact{font-size:14px}.body,.bullet,.context{text-align:justify;text-align-last:left}.context{font-style:italic}.bullet{padding-left:10px;text-indent:-10px}p{margin:7px 0}@media print{body{margin:0;font-size:11pt}h2,h3{break-after:avoid}}</style><body>'
        + body
        + "</body></html>"
    )
    check = write_reference_pdf(folder, blocks, editorial)
    check["name_present"] = profile["name"] in check["extractable_text"]
    check["email_present"] = profile["email"] in check["extractable_text"]
    check.pop("extractable_text")
    return check

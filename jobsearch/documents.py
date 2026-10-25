import hashlib
import html

from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle

from . import settings


def write_pdf(path, blocks, editorial=None):
    editorial = editorial or {}
    styles = {
        "name": ParagraphStyle(
            "name",
            fontName="Times-Bold",
            fontSize=20,
            leading=24,
            textColor=colors.black,
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
        "headline": ParagraphStyle("headline", fontName="Times-Italic", fontSize=11, leading=14, spaceAfter=4, alignment=TA_CENTER),
        "contact": ParagraphStyle("contact", fontName="Times-Roman", fontSize=9.5, leading=12, spaceAfter=4, alignment=TA_CENTER),
        "heading": ParagraphStyle(
            "heading",
            fontName="Times-Bold",
            fontSize=11,
            leading=14,
            spaceBefore=10,
            spaceAfter=2,
            keepWithNext=True,
            textColor=colors.black,
        ),
        "role": ParagraphStyle(
            "role", fontName="Times-Bold", fontSize=11, leading=14, spaceBefore=7, spaceAfter=3, keepWithNext=True
        ),
        "date": ParagraphStyle("date", fontName="Times-Italic", fontSize=10, leading=14, alignment=TA_RIGHT),
        "context": ParagraphStyle(
            "context", fontName="Times-Italic", fontSize=10, leading=13,
            spaceAfter=5, keepWithNext=True, alignment=TA_JUSTIFY,
        ),
        "body": ParagraphStyle("body", fontName="Times-Roman", fontSize=11, leading=14, spaceAfter=5, alignment=TA_JUSTIFY),
        "bullet": ParagraphStyle(
            "bullet", fontName="Times-Roman", fontSize=11, leading=14, leftIndent=10, firstLineIndent=0,
            bulletIndent=0, bulletFontName="Times-Roman", bulletFontSize=9, spaceAfter=4, alignment=TA_JUSTIFY
        ),
    }
    story = []
    for kind, text in blocks:
        if kind == "role" and " | " in text:
            title, dates = text.rsplit(" | ", 1)
            width = A4[0] - 36 * mm - 12  # Match the document frame's six-point padding on each side.
            row = Table([[Paragraph(html.escape(title), styles["role"]), Paragraph(html.escape(dates), styles["date"])]],
                        colWidths=[width * .73, width * .27], spaceBefore=7, spaceAfter=3)
            row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                     ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                     ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                     ("TOPPADDING", (0, 0), (-1, -1), 0),
                                     ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
            row.keepWithNext = True
            story.append(row)
            continue
        if kind == "heading":
            if text == editorial.get("page_break_before"):
                story.append(PageBreak())
            story.append(Paragraph(html.escape(text.upper()), styles[kind]))
            rule = HRFlowable(width="100%", thickness=.4, color=colors.black, spaceAfter=5)
            rule.keepWithNext = True
            story.append(rule)
            continue
        escaped = html.escape(text)
        if kind == "contact" and text.startswith("https://"):
            escaped = " | ".join(f'<link href="{html.escape(url, quote=True)}">{html.escape(url)}</link>' for url in text.split(" | "))
        if kind == "bullet":
            story.append(Paragraph(html.escape(text.removeprefix("- ")), styles[kind], bulletText="•"))
        else:
            story.append(Paragraph(escaped, styles[kind]))
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=f"{settings.profile()['name']} - CV",
        author=settings.profile()["name"],
    )
    doc.build(story)
    reader = PdfReader(str(path))
    text = "\n".join(p.extract_text() or "" for p in reader.pages)
    return {
        "pages": len(reader.pages),
        "extractable_text": text,
        "warnings": ["CV exceeds two pages"] if len(reader.pages) > 2 else [],
    }



def write_reference_pdf(folder, blocks, editorial=None):
    """Render with the bundled PDF library and record the master revision."""
    result = write_pdf(folder / "cv.pdf", blocks, editorial)
    if (editorial or {}).get("layout") == "two-page" and result["pages"] != 2:
        raise ValueError("Two-page CV must render to exactly two pages; revise content or page break")
    result["master_sha256"] = hashlib.sha256((settings.ROOT / "career/master-cv.md").read_bytes()).hexdigest()
    return result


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

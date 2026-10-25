import re

from . import settings, store


def index_documents():
    count = 0
    with store.connect() as db:
        for path in sorted((settings.ROOT / "docs").rglob("*.md")):
            text = path.read_text()
            relative = str(path.relative_to(settings.ROOT))
            db.execute(
                "INSERT INTO documents(path,content_hash,content,indexed_at) VALUES(?,?,?,?) ON CONFLICT(path) DO UPDATE SET content_hash=excluded.content_hash,content=excluded.content,indexed_at=excluded.indexed_at",
                (relative, store.digest(text), text, store.now()),
            )
            count += 1
    return {"indexed": count}


def search(query, limit=8):
    terms = set(re.findall(r"[\w+#.-]{2,}", query.lower()))
    if not terms:
        return []
    matches = []
    with store.connect() as db:
        for row in db.execute("SELECT path,content FROM documents"):
            for section in re.split(r"\n(?=##? )", row["content"]):
                words = set(re.findall(r"[\w+#.-]{2,}", section.lower()))
                score = len(terms & words)
                if score:
                    matches.append(
                        {
                            "source": row["path"],
                            "heading": section.splitlines()[0],
                            "score": score,
                            "text": section[:4500],
                            "warning": "Source material; not automatically a personal achievement.",
                        }
                    )
    return sorted(matches, key=lambda x: x["score"], reverse=True)[:limit]

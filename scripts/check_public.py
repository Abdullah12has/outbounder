"""Check publishable working files and staged blobs without printing private values."""
import re
import subprocess
from pathlib import Path

PRIVATE = {"career", "config", "docs", "data", "applications", "out", "output", "tmp", "references"}
ALLOWED_ROOTS = {"jobsearch", "tests", "scripts", "examples", "guides", ".agents", ".github"}
ALLOWED_FILES = {"README.md", "AGENTS.md", "CLAUDE.md", "NOTICE.md", "LICENSE", "LICENSE.md",
                 "pyproject.toml", "uv.lock", ".gitignore", ".gitattributes", ".env.example"}


def issues(name, content):
    path = Path(name)
    errors = []
    if path.parts[0] in PRIVATE or (path.parts[0] not in ALLOWED_ROOTS and name not in ALLOWED_FILES):
        errors.append("unexpected or private path")
    if path.suffix.lower() in {".pdf", ".zip", ".sqlite", ".sqlite3", ".db", ".png", ".jpg", ".pyc"}:
        errors.append("binary/generated artifact")
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        return errors + ["non-text content"]
    if re.search(r"/(?:Users|home)/[A-Za-z0-9_.-]+/", text):
        errors.append("local home path")
    for address in re.findall(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", text):
        domain = address.rsplit("@", 1)[1].lower()
        if domain not in {"example.com", "example.org", "example.net", "example.test"} and not domain.endswith(".example"):
            errors.append("non-example email address")
            break
    if re.search(r"(?:gh[pousr]_[A-Za-z0-9]{25,}|AKIA[0-9A-Z]{16}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)", text):
        errors.append("credential pattern")
    return errors


def check(root):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args])

    names = set(git("ls-files", "--cached", "--others", "--exclude-standard", "-z").decode().split("\0")) - {""}
    staged = set(git("ls-files", "-z").decode().split("\0")) - {""}
    failures = []
    for name in sorted(names):
        path = root / name
        if path.is_symlink():
            failures.append(f"{name}: symlink")
        elif path.is_file():
            failures.extend(f"{name}: {error}" for error in issues(name, path.read_bytes()))
        if name in staged:
            failures.extend(f"{name} (staged): {error}" for error in issues(name, git("show", f":{name}")))
    return failures, len(names)


def main():
    root = Path(__file__).resolve().parents[1]
    try:
        failures, count = check(root)
    except subprocess.CalledProcessError:
        raise SystemExit("Initialize Git in this repository before running the privacy check.") from None
    if failures:
        print("\n".join(failures))
        raise SystemExit(1)
    print(f"Checked {count} publishable paths and staged contents: no flagged findings.")


if __name__ == "__main__":
    main()

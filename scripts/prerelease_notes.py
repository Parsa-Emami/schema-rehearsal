"""Render draft release notes for the exact candidate before creating its tag."""
from pathlib import Path
import re
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
valid_tag = runpy.run_path(str(ROOT / "scripts/release.py"))["valid_tag"]
REPO = "https://github.com/Parsa-Emami/schema-rehearsal"


def render(tag, commit):
    if not valid_tag(tag) or "-" not in tag or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("invalid prerelease identity")
    text = (ROOT / "docs/beta-release-notes.md").read_text(encoding="utf-8")
    header, _, body = text.partition("\n")
    if header != "# SchemaRehearsal candidate" or not body.strip():
        raise ValueError("unexpected notes template")

    def absolute(match):
        target = match.group(1)
        rel = target[3:] if target.startswith("../") else "docs/" + target
        if any(part in ("", ".", "..") for part in rel.split("/")) or not (ROOT / rel).is_file():
            raise ValueError("unknown documentation target")
        return f"]({REPO}/blob/{commit}/{rel})"

    body = re.sub(r"\]\(([^)]+)\)", absolute, body)
    return f"# SchemaRehearsal {tag}\n\n[Source {commit[:12]}]({REPO}/commit/{commit})\n{body}"


if __name__ == "__main__":
    sys.stdout.write(render(*sys.argv[1:]))

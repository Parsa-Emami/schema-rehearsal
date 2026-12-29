"""Check maintained documentation links and execute selected safe quickstart examples."""
import json
import re
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/Parsa-Emami/schema-rehearsal/blob/main/"
GUIDES = ("README.md", "CONTRIBUTING.md", "SECURITY.md", "docs/getting-started.md",
          "docs/cli.md", "docs/r09-workspace.md", "docs/python-api.md", "docs/troubleshooting.md",
          "docs/development.md", "docs/release.md", "docs/architecture.md",
          "docs/adr/0002-local-contract-and-isolation.md", "docs/r15-beta-release.md",
          "docs/beta-release-notes.md", "docs/r15-closure.md", "docs/r15-closure-02.md", "docs/r15-closure-03.md", "docs/r15-final.md", "docs/r16-stable-readiness.md", "docs/support-policy.md", "docs/r16-closure.md", "docs/community.md", "docs/contribution-tasks.md", "docs/adoption-metrics.md", "docs/tutorial-first-evidence.md", "docs/maintenance.md", "docs/r18-roadmap-review.md")
HTML = ("docs/index.html", "docs/workspace/index.html")
LINK = re.compile(r"\[[^\]\n]+\]\(([^)\s]+)\)")
QUICKSTART = (("schema_rehearsal.py run examples/request-v1.json", 0, "ok"),
              ("check.py examples/finding.json", 1, "findings"))


class Document(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.ids = set()
        self.duplicates = set()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ("href", "src") and value:
                self.links.append(value)
            if key == "id" and value:
                if value in self.ids:
                    self.duplicates.add(value)
                self.ids.add(value)


def local_target(root, origin, link):
    if link.startswith(REPO):
        target = root / unquote(urlsplit(link[len(REPO):]).path)
    else:
        parsed = urlsplit(link)
        if parsed.scheme or parsed.netloc:
            if parsed.scheme not in ("http", "https", "mailto"):
                raise ValueError("unsupported link scheme")
            return None
        target = origin.parent / unquote(parsed.path) if parsed.path else origin
    target = target.resolve()
    if not target.is_relative_to(root.resolve()) or not target.exists():
        raise ValueError("missing or out-of-tree target")
    return target


def check_links(root=ROOT):
    errors = []
    count = 0
    for relative in GUIDES + HTML:
        origin = root / relative
        source = origin.read_text(encoding="utf-8")
        if origin.suffix == ".html":
            parser = Document()
            parser.feed(source)
            links = parser.links
            if parser.duplicates:
                errors.append(relative + ": duplicate HTML IDs")
        else:
            source = re.sub(r"^\x60{3,}.*?^\x60{3,}[^\n]*", "", source, flags=re.M | re.S)
            links = LINK.findall(source)
        for link in links:
            try:
                target = local_target(root, origin, link)
                if target is not None:
                    count += 1
                    if target.is_dir() and origin.suffix == ".html":
                        target = target / "index.html"
                        if not target.is_file():
                            raise ValueError("directory missing index.html")
                    fragment = urlsplit(link).fragment
                    if fragment and target.suffix == ".html":
                        parsed_target = Document()
                        parsed_target.feed(target.read_text(encoding="utf-8"))
                        if fragment not in parsed_target.ids:
                            raise ValueError("missing HTML fragment")
            except ValueError as exc:
                errors.append(relative + ": " + link + " (" + str(exc) + ")")
    return count, errors


def execute_examples(root=ROOT):
    for text, expected, status in QUICKSTART:
        for path in ("README.md", "docs/index.html"):
            if "python3 " + text not in (root / path).read_text(encoding="utf-8"):
                raise RuntimeError("quickstart drift: " + path)
        result = subprocess.run([sys.executable, *text.split()], cwd=root,
                                capture_output=True, text=True, timeout=30)
        if result.returncode != expected or json.loads(result.stdout)["status"] != status:
            raise RuntimeError("quickstart failed: " + text)
    with tempfile.TemporaryDirectory() as directory:
        request = Path(directory) / "request.json"
        report = Path(directory) / "evidence.json"
        steps = [
            (["upgrade", "examples/finding.json", "--mode", "check", "--output", str(request)], 0),
            (["validate", str(request)], 0),
            (["run", str(request), "--output", str(report)], 1),
        ]
        for args, expected in steps:
            result = subprocess.run([sys.executable, "schema_rehearsal.py", *args], cwd=root,
                                    capture_output=True, text=True, timeout=30)
            if result.returncode != expected:
                raise RuntimeError("first-report tutorial failed")
        if json.loads(report.read_text(encoding="utf-8"))["status"] != "findings":
            raise RuntimeError("first-report tutorial output mismatch")
    api = 'from contracts import read_document, upgrade_legacy\nfrom schema_api import run_request, exit_code\n\nrequest = upgrade_legacy(read_document("examples/pass.json"), "check")\nreport = run_request(request)\nassert report["status"] == "ok"\nassert exit_code(report) == 0'
    if api not in (root / "docs/python-api.md").read_text(encoding="utf-8"):
        raise RuntimeError("Python API example drift")
    subprocess.run([sys.executable, "-c", api], cwd=root, check=True, timeout=30)
    return len(QUICKSTART) + 4


def main():
    count, errors = check_links()
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    commands = execute_examples()
    print(json.dumps({"status": "ok", "local_links_checked": count,
                      "example_steps_passed": commands}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

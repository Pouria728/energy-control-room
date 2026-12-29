"""Build the public website from files in the repository. No database needed.

  python site/build.py        writes _site/

ecr/service.py uses the same functions, with data straight from the database and a working assistant.
"""
import json
import re
import shutil
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
OUT = ROOT / "_site"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def document(name):
    """A docs/ file as HTML, one heading level down, with links between documents pointing at the repository."""
    text = re.sub(r"^(#+) ", r"##\1 ", (DOCS / name).read_text(encoding="utf-8"), flags=re.M)
    text = text.replace("](data_quality.md)", "](https://github.com/Pouria728/energy-control-room/blob/main/docs/data_quality.md)")
    html = markdown.markdown(text, extensions=["tables"])
    return html.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")


def page():
    test = read(ROOT / "eval" / "results.json")
    parts = {"WEEK": document(max(DOCS.glob("week_*.md")).name), "QUALITY": document("data_quality.md"),
             "ACCURACY": f"{test['correct']} of {test['total']}"}
    html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    for name, value in parts.items():
        html = html.replace(f"<!--{name}-->", value)
    return html


def bundle(data, live):
    """Everything the page's script needs. `live` turns on the question box."""
    return {**data, "live": live, "model": read(DOCS / "model_results.json"), "answers": read(DOCS / "site_answers.json")}


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir()
    (OUT / "index.html").write_text(page(), encoding="utf-8")
    (OUT / "data.json").write_text(json.dumps(bundle(read(DOCS / "site_data.json"), live=False), ensure_ascii=False,
                                              separators=(",", ":")), encoding="utf-8")
    for path in (ROOT / "site" / "style.css", ROOT / "site" / "app.js", DOCS / "dashboard.png"):
        shutil.copy(path, OUT / path.name)


if __name__ == "__main__":
    main()

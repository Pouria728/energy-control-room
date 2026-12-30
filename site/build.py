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
    return html.replace("<table>", '<div class="table-responsive"><table class="table table-vcenter">').replace("</table>", "</table></div>")


def panel(number, title, body):
    """One fold-out part of the accordion, in Tabler's markup."""
    return f"""<div class="accordion-item"><h3 class="accordion-header"><button class="accordion-button collapsed" type="button" data-bs-toggle="collapse" data-bs-target="#doc-{number}" aria-expanded="false" aria-controls="doc-{number}">{title}<span class="accordion-button-toggle"><svg class="icon"><use href="icons.svg#chevron-down"/></svg></span></button></h3>
<div id="doc-{number}" class="accordion-collapse collapse" data-bs-parent="#docs"><div class="accordion-body markdown">{body}</div></div></div>"""


def page():
    test = read(ROOT / "eval" / "results.json")
    documents = [
        ("The week in the market, a one-page note", document(max(DOCS.glob("week_*.md")).name)),
        ("What we saw in the source data, and our evidence", document("data_quality.md")),
        ("The Power BI report", '<p>The same tables also feed a Power BI report. This is a picture of it; its price is the wholesale market price, not a household bill. The file is in the '
         'repository.</p><img class="img-fluid rounded border" src="dashboard.png" loading="lazy" alt="Power BI report for one week: '
         'renewable share, price, peak demand, forecast error, demand by hour and generation by source">'),
        ("Tools used", '<p>Python, SQL Server, dbt, LightGBM, Claude, n8n, Power BI and GitHub Actions. This site uses '
         '<a href="https://tabler.io">Tabler</a> and <a href="https://echarts.apache.org">Apache ECharts</a>.</p>'),
    ]
    parts = {"DOCS": "\n".join(panel(i, *d) for i, d in enumerate(documents)),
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
    for path in (ROOT / "site" / "style.css", ROOT / "site" / "app.js", ROOT / "site" / "icons.svg", DOCS / "dashboard.png"):
        shutil.copy(path, OUT / path.name)


if __name__ == "__main__":
    main()

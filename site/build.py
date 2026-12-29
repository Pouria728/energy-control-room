"""Build the public page from the files in docs/. No database needed.

  python site/build.py        writes _site/index.html
"""
import json
import re
import shutil
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
REPO = "https://github.com/Pouria728/energy-control-room"
OUT = ROOT / "_site"

CSS = """
:root { color-scheme: light; --ink: #191919; --soft: #5f5f5f; --line: #e4e4e4; --accent: #1b66bd; }
* { box-sizing: border-box; }
body { margin: 0; color: var(--ink); background: #fff; font: 17px/1.6 "Segoe UI", system-ui, sans-serif; }
main { max-width: 56rem; margin: 0 auto; padding: 3rem 16px 5rem; }
h1 { font-size: 2.1rem; line-height: 1.2; margin: 0 0 .5rem; }
h2 { font-size: 1.45rem; line-height: 1.3; margin: 3.5rem 0 1rem; }
h3 { font-size: 1.1rem; margin: 2rem 0 .5rem; }
p, li { max-width: 44rem; }
a { color: var(--accent); }
nav { display: flex; flex-wrap: wrap; gap: .4rem 1.4rem; margin: 1.5rem 0 2rem; }
img { display: block; width: 100%; height: auto; border: 1px solid var(--line); }
.scroll { overflow-x: auto; }
table { border-collapse: collapse; margin: 1rem 0; font-variant-numeric: tabular-nums; }
th, td { text-align: left; padding: .45rem 1.6rem .45rem 0; border-bottom: 1px solid var(--line); }
code { font-size: .9em; overflow-wrap: anywhere; }
.soft { color: var(--soft); }
"""


def document(name):
    """A docs/ file as HTML: its title becomes a section heading, links to other docs point at the repository."""
    text = (ROOT / "docs" / name).read_text(encoding="utf-8")
    text = re.sub(r"^(#+) ", r"#\1 ", text, flags=re.M)
    text = text.replace("](data_quality.md)", "](#data-quality)")
    html = markdown.markdown(text, extensions=["tables"])
    return html.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")


def main():
    r = json.loads((ROOT / "docs" / "model_results.json").read_text(encoding="utf-8"))
    note = max((ROOT / "docs").glob("week_*.md")).name
    total, kinds = r["overall"], r["by_day_type"]
    rows = [("All hours", total), ("Working days", kinds["working day"]), ("Weekends", kinds["weekend"]),
            ("Regional holidays", kinds["regional holiday"]), ("National holidays", kinds["national holiday"])]
    table = "".join(f"<tr><td>{name}</td><td>{v['hours']:,}</td><td>{v['baseline_mape']:.2f}%</td>"
                    f"<td><strong>{v['model_mape']:.2f}%</strong></td></tr>" for name, v in rows)
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Energy control room</title>
<meta name="description" content="Daily electricity data for mainland Spain, tested, forecast and explained.">
<style>{CSS}</style>
</head>
<body><main>
<h1>Energy control room</h1>
<p>Electricity in mainland Spain, collected and tested every morning. Tomorrow's hourly demand is forecast with an
average error of <strong>{total['model_mape']:.2f}%</strong>, against {total['baseline_mape']:.2f}% for assuming the same as last week.</p>
<nav><a href="#dashboard">Dashboard</a><a href="#forecast">Forecast</a><a href="#week">This week's note</a>
<a href="#data-quality">Data quality</a><a href="{REPO}">Code on GitHub</a></nav>
<section id="dashboard"><h2>Dashboard</h2>
<a href="dashboard.png"><img src="dashboard.png" alt="Dashboard with renewable share, average price, peak demand and forecast error for the week, a demand line chart and a generation chart by source"></a></section>
<section id="forecast"><h2>Model against baseline</h2>
<p>Tested from {r['test'][0]} to {r['test'][1]}, a period the model had not seen. The baseline is the same hour one week earlier.</p>
<div class="scroll"><table><thead><tr><th>Period</th><th>Hours</th><th>Baseline error</th><th>Model error</th></tr></thead><tbody>{table}</tbody></table></div>
<p>The model beats the baseline on {r['days_model_beats_baseline_pct']:.0f}% of days and loses on the rest. Its worst day was
{r['worst_days'][0]['date']}, with an error of {r['worst_days'][0]['model_mape']:.1f}%.</p></section>
<section id="week">{document(note)}</section>
<section id="data-quality">{document("data_quality.md")}</section>
<p class="soft">Data: Red Eléctrica (REData API) and Open-Meteo, CC BY 4.0. This is an independent project, not affiliated with either.</p>
</main></body></html>
"""
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir()
    (OUT / "index.html").write_text(html, encoding="utf-8")
    shutil.copy(ROOT / "docs" / "dashboard.png", OUT / "dashboard.png")


if __name__ == "__main__":
    main()

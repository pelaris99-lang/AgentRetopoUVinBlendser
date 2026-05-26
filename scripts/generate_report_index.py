from __future__ import annotations

import html
import re
import sys
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = ROOT / "reports"
EXPERIMENT_INDEX = ROOT / "docs" / "experiments" / "INDEX.md"


def esc(value):
    return html.escape("" if value is None else str(value))


def file_uri(path):
    try:
        return Path(path).resolve().as_uri()
    except Exception:
        return str(path)


def first_match(pattern, text, default=""):
    match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        return default
    return re.sub(r"\s+", " ", match.group(1)).strip()


def report_cards():
    cards = []
    reports = sorted(set(REPORTS_DIR.glob("research_summary_*.html")) | set(REPORTS_DIR.glob("phase_*.html")))
    for report in reports:
        text = report.read_text(encoding="utf-8", errors="replace")
        title = first_match(r"<h1>(.*?)</h1>", text, report.stem)
        status = first_match(r'class="value (?:status-[^"]+)">(.*?)</div>', text, "Unknown")
        summary = first_match(r'<p class="note">(.*?)</p>', text, "")
        first_image = first_match(r'<img src="([^"]+)"', text, "")
        cards.append(
            f"""
            <article class="report-card">
              <a class="thumb" href="{file_uri(report)}">
                {'<img src="' + esc(first_image) + '" alt="report preview">' if first_image else '<span>No preview</span>'}
              </a>
              <div>
                <div class="meta">{esc(report.name)}</div>
                <h2><a href="{file_uri(report)}">{esc(title)}</a></h2>
                <div class="status">{esc(status)}</div>
                <p>{esc(summary)}</p>
              </div>
            </article>
            """
        )
    return "\n".join(cards) or "<p>No phase reports generated yet.</p>"


def experiment_rows(limit=8):
    if not EXPERIMENT_INDEX.exists():
        return '<tr><td colspan="5">No experiment index found.</td></tr>'
    rows = []
    for line in EXPERIMENT_INDEX.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.startswith("| "):
            continue
        parts = [part.strip() for part in line.strip("|").split("|")]
        if len(parts) != 5 or parts[0] in {"ID", "---"}:
            continue
        rows.append(parts)
    rows = rows[-limit:]
    return "\n".join(
        f"<tr><td>{esc(row[0])}</td><td>{esc(row[1])}</td><td>{esc(row[2])}</td><td>{esc(row[3])}</td><td>{esc(row[4])}</td></tr>"
        for row in rows
    )


def artifact_links():
    artifacts = [
        ROOT / "runs" / "visual_compare_small_20000_adaptive70_v2" / "visual_compare_report.json",
        ROOT / "runs" / "visual_compare_large_30000_adaptive60" / "visual_compare_report.json",
        ROOT / "runs" / "uv_00_seam_overlay_small_v2" / "uv_seam_overlay_report.json",
        ROOT / "runs" / "uv_00_inventory" / "uv_inventory.json",
        ROOT / "runs" / "uv_00_inventory" / "uv_seam_plan.json",
        ROOT / "docs" / "EXPERIMENT_LOG.md",
    ]
    links = []
    for path in artifacts:
        if path.exists():
            rel = path.relative_to(ROOT)
            links.append(f'<li><a href="{file_uri(path)}">{esc(rel)}</a></li>')
    return "\n".join(links)


def main():
    output = REPORTS_DIR / "nightly_progress_dashboard.html"
    output.parent.mkdir(parents=True, exist_ok=True)
    page = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Grace Agent Retopo Nightly Progress</title>
  <style>
    :root {{
      --bg: #f6f7fb;
      --ink: #172033;
      --muted: #657083;
      --panel: #fff;
      --line: #d8deea;
      --accent: #245f9f;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font: 14px/1.55 -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif;
    }}
    header {{
      padding: 30px 38px;
      color: #fff;
      background: #111827;
    }}
    header h1 {{ margin: 0 0 8px; font-size: 28px; letter-spacing: 0; }}
    header p {{ margin: 0; color: #cbd5e1; }}
    main {{ max-width: 1180px; margin: 24px auto 56px; padding: 0 24px; }}
    section {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 22px;
      margin: 18px 0;
      box-shadow: 0 1px 2px rgba(16, 24, 40, 0.05);
    }}
    h2 {{ margin: 0 0 10px; font-size: 18px; }}
    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .report-card {{
      display: grid;
      grid-template-columns: 220px 1fr;
      gap: 16px;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px;
      margin: 12px 0;
      background: #fbfcff;
    }}
    .thumb {{
      display: grid;
      place-items: center;
      min-height: 150px;
      background: #0f172a;
      border-radius: 6px;
      overflow: hidden;
      color: #cbd5e1;
    }}
    .thumb img {{ width: 100%; height: 150px; object-fit: contain; display: block; }}
    .meta {{ color: var(--muted); font-size: 12px; }}
    .status {{ display: inline-block; margin: 4px 0 8px; padding: 3px 9px; border-radius: 999px; background: #edf2f9; font-weight: 700; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ border-bottom: 1px solid var(--line); padding: 9px 8px; text-align: left; vertical-align: top; }}
    th {{ color: var(--muted); font-size: 12px; text-transform: uppercase; }}
    li {{ margin: 6px 0; }}
    @media (max-width: 780px) {{
      main {{ padding: 0 14px; }}
      .report-card {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>Grace Agent Retopo Nightly Progress</h1>
    <p>Generated {esc(datetime.now().isoformat(timespec="seconds"))} · report index for the overnight agent run</p>
  </header>
  <main>
    <section>
      <h2>Phase Reports</h2>
      {report_cards()}
    </section>
    <section>
      <h2>Latest Experiments</h2>
      <table>
        <thead><tr><th>ID</th><th>Date</th><th>Experiment</th><th>Status</th><th>Key lesson</th></tr></thead>
        <tbody>{experiment_rows()}</tbody>
      </table>
    </section>
    <section>
      <h2>Key Artifacts</h2>
      <ul>{artifact_links()}</ul>
    </section>
  </main>
</body>
</html>
"""
    output.write_text(page, encoding="utf-8")
    print(f"wrote {output}")


if __name__ == "__main__":
    main()

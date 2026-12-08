#!/usr/bin/env python3
"""Monthly Google Scholar citation digest, based on first-seen citation records."""
from __future__ import annotations
import json
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def read_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default

def monthly_report(today=None):
    today = today or date.today()
    first_this_month = today.replace(day=1)
    last_month_end = first_this_month - timedelta(days=1)
    start = last_month_end.replace(day=1)
    config = read_json(ROOT / "config.json", {})
    profile = read_json(ROOT / "data/profile.json", {}) or {}
    papers = read_json(ROOT / "data/papers.json", []) or []
    path = ROOT / "data/citations.jsonl"
    citations = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                citations.append(json.loads(line))
    counts = Counter()
    for row in citations:
        seen = str(row.get("first_seen_date") or "")[:10]
        if not row.get("bootstrap") and start.isoformat() <= seen <= last_month_end.isoformat():
            if row.get("paper_id") is not None:
                counts[str(row["paper_id"])] += 1
    papers_by_id = {str(p.get("id")): p for p in papers}
    def lifetime(p):
        for key in ("citation_count", "cited_by", "citations", "cited_by_count"):
            v = p.get(key)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return str(int(v))
            if isinstance(v, str) and v.replace(",", "").isdigit():
                return str(int(v.replace(",", "")))
        history = p.get("citation_count_history")
        if isinstance(history, dict) and history:
            v = list(history.values())[-1]
            if isinstance(v, (int, float)):
                return str(int(v))
        return "N/A"
    name = config.get("display_name") or profile.get("name") or "Google Scholar"
    lines = [f"# {name}: Monthly citation update", "", f"**Period:** {start.isoformat()} to {last_month_end.isoformat()} (UTC collection dates)", "", f"**Newly recorded citations:** {sum(counts.values())} across {len(counts)} papers", "", "| Paper | New citations | Total citations |", "|---|---:|---:|"]
    for pid, count in sorted(counts.items(), key=lambda item: (-item[1], (papers_by_id.get(item[0], {}).get("title") or "").lower())):
        p = papers_by_id.get(pid, {})
        title = str(p.get("title") or f"Paper {pid}").replace("|", "\|").replace("\n", " ")
        link = p.get("link")
        title_cell = f"[{title}]({link})" if isinstance(link, str) and link.startswith("https://") else title
        lines.append(f"| {title_cell} | +{count} | {lifetime(p)} |")
    if not counts:
        lines.append("| No new citations recorded | 0 | |")
    lines += ["", "_New citations means citing records first observed by Scholar Monitor during this month, excluding bootstrap records. It does not necessarily mean citing papers published this month._", "_Total citations are the latest stored publication totals; N/A means the field could not be identified._", ""]
    return "\n".join(lines)

if __name__ == "__main__":
    sys.stdout.write(monthly_report())



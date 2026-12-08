#!/usr/bin/env python3
"""Remove citation rows whose paper_id is absent from data/papers.json.

Dry run by default. Run with --apply to write the filtered file.
Does not call SerpAPI or change papers.json.
"""
import argparse
import json
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Back up and replace citations.jsonl")
    args = parser.parse_args()
    papers_file = ROOT / "data" / "papers.json"
    citations_file = ROOT / "data" / "citations.jsonl"
    if not papers_file.is_file() or not citations_file.is_file():
        parser.error("Expected data/papers.json and data/citations.jsonl in the repository")
    papers = json.loads(papers_file.read_text(encoding="utf-8"))
    if not isinstance(papers, list) or not papers:
        parser.error("papers.json must contain a non-empty list; refusing to clean")
    valid_ids = {str(p["id"]) for p in papers if isinstance(p, dict) and p.get("id")}
    if len(valid_ids) != len(papers):
        parser.error("Missing or duplicate publication IDs; refusing to clean")
    kept, removed = [], []
    for number, line in enumerate(citations_file.read_text(encoding="utf-8").splitlines(keepends=True), 1):
        if not line.strip():
            kept.append(line)
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            parser.error(f"Invalid JSON at line {number}: {exc}")
        if not isinstance(row, dict):
            parser.error(f"Expected object at line {number}")
        (kept if str(row.get("paper_id", "")) in valid_ids else removed).append(line)
    print(f"Valid paper IDs: {len(valid_ids)}")
    print(f"Citation records kept: {sum(bool(x.strip()) for x in kept)}")
    print(f"Citation records to remove: {len(removed)}")
    print("Removed paper IDs:", dict(Counter(str(json.loads(x).get("paper_id", "<missing>")) for x in removed)))
    if not args.apply:
        print("DRY RUN ONLY. To apply: python scripts/cleanup_citations.py --apply")
        return
    if not removed:
        print("No changes necessary.")
        return
    backup = citations_file.with_name("citations.backup." + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + ".jsonl")
    shutil.copy2(citations_file, backup)
    temp = citations_file.with_suffix(".jsonl.tmp")
    temp.write_text("".join(kept), encoding="utf-8")
    temp.replace(citations_file)
    print(f"Cleaned file saved. Backup: {backup}")

if __name__ == "__main__":
    main()

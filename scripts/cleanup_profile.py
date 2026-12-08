#!/usr/bin/env python3
"""Audit and optionally remove inherited papers/citations using a fresh Scholar author list.

Default is preview. --apply modifies data/papers.json and data/citations.jsonl.
Never removes profile.json or valid-paper citation history. No cited-by API calls.
"""
from __future__ import annotations
import argparse
import json
import os
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'

def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()
    config = read_json(ROOT / 'config.json')
    scholar_id = config.get('scholar_id')
    if scholar_id != 'iHVsz6kAAAAJ':
        ap.error('Unexpected scholar_id. Expected iHVsz6kAAAAJ; refusing to proceed.')
    key = os.environ.get('SERPAPI_KEY')
    if not key:
        ap.error('SERPAPI_KEY is required')
    from serpapi import GoogleSearch
    # Fetch all pages, independently of the stored paper IDs.
    fresh = []
    start = 0
    while True:
        response = GoogleSearch({'engine': 'google_scholar_author', 'author_id': scholar_id,
                                 'hl': 'en', 'num': 100, 'start': start, 'api_key': key}).get_dict()
        if response.get('error'):
            ap.error('SerpAPI author request failed: ' + str(response['error']))
        articles = response.get('articles')
        if not isinstance(articles, list):
            ap.error('Missing articles list in author response; refusing cleanup')
        fresh.extend(articles)
        if len(articles) < 100:
            break
        start += 100
        if start >= 10000:
            ap.error('Pagination safety limit reached')
    if not fresh:
        ap.error('Author profile returned no papers; refusing cleanup')
    # Refuse to treat papers lacking citation_id as authoritative: the scraper uses
    # a fallback hash, which cannot safely be matched without importing its logic.
    ids = [str(a['citation_id']) for a in fresh if a.get('citation_id')]
    if len(ids) != len(fresh) or len(set(ids)) != len(ids):
        ap.error('Missing or duplicate citation_id in fresh profile; refusing cleanup')
    allowed = set(ids)
    papers_path = DATA / 'papers.json'
    citations_path = DATA / 'citations.jsonl'
    papers = read_json(papers_path)
    if not isinstance(papers, list) or not papers:
        ap.error('Invalid or empty papers.json')
    retained_papers = [p for p in papers if str(p.get('id')) in allowed]
    removed_papers = [p for p in papers if str(p.get('id')) not in allowed]
    # Sanity check: protect against an unexpectedly sparse/incomplete author response.
    if not retained_papers or len(retained_papers) < len(papers) * 0.2:
        ap.error('Less than 20% of stored papers match; refusing cleanup. Inspect profile and IDs.')
    retained_rows, removed_rows = [], []
    for n, line in enumerate(citations_path.read_text(encoding='utf-8').splitlines(keepends=True), 1):
        if not line.strip():
            retained_rows.append(line)
            continue
        try:
            row = json.loads(line)
        except ValueError as exc:
            ap.error(f'Invalid JSONL line {n}: {exc}')
        if not isinstance(row, dict):
            ap.error(f'Unexpected JSONL record at line {n}')
        (retained_rows if str(row.get('paper_id')) in allowed else removed_rows).append(line)
    print('Scholar ID:', scholar_id)
    print('Fresh profile papers:', len(allowed))
    print('Stored papers kept:', len(retained_papers))
    print('Stored papers to remove:', len(removed_papers))
    print('Citation records kept:', sum(bool(x.strip()) for x in retained_rows))
    print('Citation records to remove:', len(removed_rows))
    for p in removed_papers[:30]:
        print('REMOVE PAPER:', p.get('id'), '|', p.get('title'))
    if len(removed_papers) > 30:
        print(f'... plus {len(removed_papers)-30} additional papers')
    if not args.apply:
        print('PREVIEW ONLY. No files changed.')
        return
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    for source in (papers_path, citations_path):
        shutil.copy2(source, source.with_name(source.name + '.' + stamp + '.bak'))
    papers_tmp = papers_path.with_suffix('.json.tmp')
    cites_tmp = citations_path.with_suffix('.jsonl.tmp')
    papers_tmp.write_text(json.dumps(retained_papers, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    cites_tmp.write_text(''.join(retained_rows), encoding='utf-8')
    papers_tmp.replace(papers_path)
    cites_tmp.replace(citations_path)
    print('Applied cleanup. Timestamped backups created locally in runner.')

if __name__ == '__main__':
    main()

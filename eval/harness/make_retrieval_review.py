import json, sys
from collections import Counter
from pathlib import Path
EVAL = Path(sys.argv[1])
rows = [json.loads(l) for l in open(EVAL/"data/retrieval_queries.jsonl")]
types = Counter(t for r in rows for t in r["query_types"])
L = ["# Dev retrieval queries: review sheet (claude-draft, 4 Dec 2026)", "",
 f"File: `eval/data/retrieval_queries.jsonl`, {len(rows)} queries, all `status: draft`, `labeller: claude-draft`. "
 "The scorer skips drafts unless `--allow-draft`; set `status` to `final` (and `labeller` to you) as you approve.", "",
 "**How gold was chosen:** from inventory_dev.csv, the manifest, the final dev extraction/Q&A cases, and frame contact sheets "
 "of 11 thinly described videos (m_002-004, m_013-014, m_016-018, m_021, m_023, m_025). The app's search was never called. "
 "No audio was transcribed, so speech-based labels rely on the inventory and the extraction evidence.", "",
 "**Library rules:** one media = one record in the app (upload log), so Recall@5 counts media directly. m_066 and m_067 were "
 "rejected at upload and are in no gold set. Near-dups that are in the library (m_064, m_065, m_068, m_069) count as relevant "
 "alongside their original. Every multi-relevant set has 5 or fewer items, so Recall@5 of 1.0 is reachable.", "",
 "**Mix:** " + ", ".join(f"{k} {v}" for k, v in types.most_common()) + " (a query can have several types).", "",
 "**Checked:** all relevant ids exist in the manifest and uploaded ok; the file loads in scoring/common.py and scores in "
 "scoring/retrieval.py; a `--fake --allow-draft` run went through end to end (fake numbers, not for reporting).", "",
 "**Generator:** `eval/harness/make_retrieval_queries.py` (refuses to overwrite the jsonl). Edit the jsonl directly from now on.", "",
 f"## Please check first ({sum(r['uncertain'] for r in rows)} uncertain)", "",
 "| id | query | relevant | question for you |", "|---|---|---|---|"]
for r in rows:
    if r["uncertain"]:
        L.append(f"| {r['query_id']} | {r['query']} | {', '.join(r['relevant_media'])} | {r['review_notes']} |")
L += ["", "## All queries", "", "| id | query | types | relevant | note |", "|---|---|---|---|---|"]
for r in rows:
    L.append(f"| {r['query_id']}{' ⚠' if r['uncertain'] else ''} | {r['query']} | {', '.join(r['query_types'])} | {', '.join(r['relevant_media'])} | {r['review_notes']} |")
L += ["", "## Gaps", "",
 "- Speech-only is thin (1 query, rq_dev_26): without transcripts I could not find facts that are only spoken. If you remember a spoken-only detail from m_004, m_011, m_013 or m_020, add a query.",
 "- No lifestyle items exist, so no lifestyle queries. No not-found queries: Recall@5 is undefined with no relevant media (those live in Q&A).",
 "- Library items with no query: " + ", ".join(sorted(set(r2["m_id"] for r2 in __import__("csv").DictReader(open(EVAL/"logs/upload_dev_2026-12-05.csv")) if r2["status"]=="ok") - {m for r in rows for m in r["relevant_media"]})) + " (some appear only as distractors). Fine for Recall@5; add queries if you want coverage."]
(EVAL/"data/retrieval_queries_review.md").write_text("\n".join(L) + "\n")
print("ok")

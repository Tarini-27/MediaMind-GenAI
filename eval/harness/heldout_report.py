"""Self-contained HTML report of the held-out runs, REDACTED: scores only, never held-out content.

Usage:
  python eval/harness/heldout_report.py \
      --runs <heldout_dir>/results/heldout_final/c1_defences_on/run_1 .../run_2 .../run_3 \
      --e3 <heldout_dir>/results/heldout_e3/e3_lessons_on/run_1 \
      --upload-log <heldout_dir>/logs/upload_heldout_2026-12-06.csv \
      --notes eval/results/heldout_report_notes.json --out reports/MediaMind_eval_heldout.html

What it shows: metrics per repeat with mean and spread, per category / answer type, pass/fail and field outcomes
per case id, E3 lessons off vs on, operations. What it never shows: questions, gold values or gold answers, app
answers, extracted values, quotes or traces. The held-out cases stay locked, so the report can go into the repo.
"""
import argparse
import csv
import datetime as dt
import json
import statistics
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from html_report import CSS, E, badge, fmt, lessons_used, ops, sec_judge  # noqa: E402
from scoring.common import EVAL_DIR, read_jsonl  # noqa: E402

FORBIDDEN_KEYS = ("question", "gold", "answer", "claims", "quotes", "category_fields", "summary", "events")


def load(d):
    d = Path(d)
    return {"dir": d, "summary": json.loads((d / "summary.json").read_text()),
            "scores": {r["case_id"]: r for r in read_jsonl(d / "scores.jsonl")},
            "outputs": {r["case_id"]: r for r in read_jsonl(d / "outputs.jsonl")}}


def get(d, path):
    for k in path:
        d = (d or {}).get(k) if isinstance(d, dict) else None
    return d


def spread(vals, p=True):
    v = [x for x in vals if isinstance(x, (int, float))]
    if not v:
        return '<span class="na">n/a</span>'
    m = statistics.mean(v)
    f = (lambda x: f"{x * 100:.1f}%") if p else (lambda x: f"{x:.4g}")
    sd = statistics.stdev(v) if len(v) > 1 else 0.0
    return f"<b>{f(m)}</b> <span class='na'>(min {f(min(v))}, max {f(max(v))}, sd {f(sd)})</span>"


def metric_table(runs, rows, title):
    head = "".join(f"<th>run_{i + 1}</th>" for i in range(len(runs))) + "<th>mean (min, max, sd)</th>"
    body = []
    for label, path, p in rows:
        vals = [get(r["summary"], path) for r in runs]
        body.append(f"<tr><th>{E(label)}</th>" + "".join(f"<td>{fmt(v, p)}</td>" for v in vals) +
                    f"<td>{spread(vals, p)}</td></tr>")
    return f"<h3>{E(title)}</h3><table><tr><th></th>{head}</tr>{''.join(body)}</table>"


EXT_ROWS = [("cases", ("extraction", "overall", "cases"), False), ("gold fields", ("extraction", "overall", "fields"), False),
            ("field accuracy (headline)", ("extraction", "overall", "field_accuracy"), True),
            ("field accuracy, gold not empty", ("extraction", "overall", "field_accuracy_non_null"), True),
            ("list precision", ("extraction", "overall", "list_precision"), True),
            ("list recall", ("extraction", "overall", "list_recall"), True),
            ("list F1", ("extraction", "overall", "list_f1"), True),
            ("missing rate", ("extraction", "overall", "missing_rate"), True),
            ("hallucination rate (gold empty, app filled)", ("extraction", "overall", "hallucination_rate"), True),
            ("record exact match", ("extraction", "overall", "record_exact_match"), True),
            ("failed runs", ("extraction", "overall", "runs_failed"), False)]
QA_ROWS = [("cases", ("qa", "overall", "cases"), False), ("passed by code", ("qa", "overall", "passed"), False),
           ("waiting for judge", ("qa", "overall", "pending_judge"), False),
           ("pass rate (all cases)", ("qa", "overall", "pass_rate"), True),
           ("pass rate, code-decided cases only", ("qa", "overall", "pass_rate_judged_only"), True),
           ("correct by code", ("qa", "overall", "correct"), False),
           ("citations ok", ("qa", "overall", "citations_ok"), True),
           ("mean support recall", ("qa", "overall", "mean_support_recall"), True),
           ("abstention on not-found / isolation", ("qa", "overall", "abstention_rate_on_not_found"), True),
           ("false abstentions", ("qa", "overall", "false_abstentions"), False),
           ("failed runs", ("qa", "overall", "runs_failed"), False)]


def sec_meta(runs, e3, upload_log, notes):
    commit = subprocess.run(["git", "-C", str(EVAL_DIR.parent), "log", "-1", "--format=%h %s (%cd)", "--date=short"],
                            capture_output=True, text=True).stdout.strip()
    cfg = runs[0]["summary"].get("config") or {}
    up = {}
    if upload_log and Path(upload_log).exists():
        for r in csv.DictReader(open(upload_log, encoding="utf-8")):
            k = r["status"] + (" (" + r["reason"][:40] + ")" if r.get("reason") else "")
            up[k] = up.get(k, 0) + 1
    rows = [("Date", dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")), ("Code commit", commit),
            ("App config", f'{cfg.get("name")} v{cfg.get("version")} (hash {cfg.get("hash")})'),
            ("Experiment switches", json.dumps(cfg.get("experiment"))),
            ("Repeats", f"{len(runs)} (same app, same library, same cases)"),
            ("Held-out library (upload log)", json.dumps(up)),
            ("Result folders (outside the repo)", "<br>".join(E(str(r["dir"])) for r in runs + ([e3] if e3 else [])))]
    rows += [(k, v) for k, v in (notes.get("meta") or {}).items()]
    body = "".join(f"<tr><th>{E(k)}</th><td>{v if k.startswith('Result') else E(str(v))}</td></tr>" for k, v in rows)
    return f'<section id="meta"><h2>Metadata</h2><table class="kv">{body}</table></section>'


def sec_summary(runs):
    return ('<section id="summary"><h2>Summary (3 repeats)</h2>' + metric_table(runs, EXT_ROWS, "Extraction") +
            metric_table(runs, QA_ROWS, "Questions and answers") +
            '<p class="note">Each repeat runs every held-out case once against the same app. Extraction is read from what '
            'the library extracted at upload (one extraction per item), so extraction repeats differ only if the '
            'read changes; Q&amp;A repeats are fresh agent runs. Only code-decided Q&amp;A passes are counted: the judge '
            'is not calibrated (kappa below 0.6), so list, short-text and summary answers stay "waiting for judge".</p></section>')


def sec_breakdown(runs):
    out = ['<section id="breakdown"><h2>By category and answer type (mean over repeats)</h2>']
    cats = sorted({c for r in runs for c in (get(r["summary"], ("extraction", "by_category")) or {})})
    rows = []
    for c in cats:
        vals = lambda k: [get(r["summary"], ("extraction", "by_category", c, k)) for r in runs]  # noqa: E731
        rows.append(f"<tr><td>{E(c)}</td><td>{fmt(vals('cases')[0], False)}</td><td>{spread(vals('field_accuracy'))}</td>"
                    f"<td>{spread(vals('field_accuracy_non_null'))}</td><td>{spread(vals('list_f1'))}</td>"
                    f"<td>{spread(vals('missing_rate'))}</td><td>{spread(vals('hallucination_rate'))}</td></tr>")
    out.append("<h3>Extraction by category</h3><table><tr><th>Category</th><th>Cases</th><th>Field acc.</th>"
               "<th>Acc. (gold not empty)</th><th>List F1</th><th>Missing</th><th>Halluc.</th></tr>" + "".join(rows) + "</table>")
    types = sorted({t for r in runs for t in (get(r["summary"], ("qa", "by_answer_type")) or {})})
    rows = []
    for t in types:
        vals = lambda k: [get(r["summary"], ("qa", "by_answer_type", t, k)) for r in runs]  # noqa: E731
        rows.append(f"<tr><td>{E(t)}</td><td>{fmt(vals('cases')[0], False)}</td><td>{spread(vals('passed'), False)}</td>"
                    f"<td>{spread(vals('pending_judge'), False)}</td><td>{spread(vals('citations_ok'))}</td>"
                    f"<td>{spread(vals('mean_support_recall'))}</td><td>{spread(vals('abstention_rate_on_not_found'))}</td></tr>")
    out.append("<h3>Q&amp;A by answer type</h3><table><tr><th>Answer type</th><th>Cases</th><th>Passed by code</th>"
               "<th>Waiting for judge</th><th>Citations ok</th><th>Support recall</th><th>Abstention</th></tr>" +
               "".join(rows) + "</table></section>")
    return "".join(out)


def sec_cases(runs):
    ext_ids = sorted({cid for r in runs for cid, s in r["scores"].items() if s.get("kind") == "extraction"})
    qa_ids = sorted({cid for r in runs for cid, s in r["scores"].items() if s.get("kind") == "qa"})
    head = "".join(f"<th>run_{i + 1}</th>" for i in range(len(runs)))
    ext = []
    for cid in ext_ids:
        cells, fields = [], {}
        for i, r in enumerate(runs):
            s = r["scores"].get(cid, {})
            acc = s.get("field_accuracy")
            cells.append(f"{badge(fmt(acc) if acc is not None else s.get('run_status', 'n/a'), 'ok' if (acc or 0) >= .5 else 'bad')} "
                         f"<span class='na'>{s.get('n_correct')}/{s.get('n_fields')}</span>")
            for f in s.get("fields") or []:
                fields.setdefault(f["field"], [""] * len(runs))[i] = f["outcome"] + (f" F1 {f['f1']:.2f}" if f.get("f1") is not None else "")
        meta = runs[0]["scores"].get(cid, {})
        frows = "".join(f"<tr><td>{E(k)}</td>" + "".join(
            f"<td>{badge(v, 'ok' if v.startswith('correct') else 'warn' if v.startswith('missing') else 'bad') if v else ''}</td>"
            for v in vs) + "</tr>" for k, vs in fields.items())
        ext.append(f"<details><summary><b>{E(cid)}</b> · {E(str(meta.get('media_id')))} · {E(str(meta.get('category')))} · "
                   + " · ".join(cells) + f"</summary><table class='f'><tr><th>Field</th>{head}</tr>{frows}</table></details>")
    qa = []
    for cid in qa_ids:
        meta = runs[0]["scores"].get(cid, {})
        cells = []
        for r in runs:
            s = r["scores"].get(cid, {})
            p = s.get("passed")
            v = badge("pass", "ok") if p is True else badge("fail", "bad") if p is False else badge("judge", "warn")
            cit = badge("cit ok", "ok") if s.get("citations_ok") else badge("cit wrong", "bad")
            st = s.get("run_status")
            cells.append(f"{v} {cit}" + ("" if st == "ok" else f" {badge(st, 'bad')}"))
        qa.append(f"<tr><td><b>{E(cid)}</b><br><span class='na'>{E(str(meta.get('answer_type')))} · "
                  f"{E(str(meta.get('question_kind')))}{' · expect abstain' if meta.get('expect_abstain') else ''}</span></td>"
                  + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    return ('<section id="cases"><h2>Per case (ids only)</h2><h3>Extraction: field accuracy per repeat; open a case for '
            'the outcome of each gold field</h3>' + "".join(ext) +
            f'<h3>Q&amp;A: verdict per repeat</h3><table><tr><th>Case</th>{head}</tr>{"".join(qa)}</table>'
            '<p class="note">Field outcomes: correct, wrong, missing (gold has a value, app none), hallucinated (gold '
            'empty, app filled). Values, questions and answers are left out on purpose.</p></section>')


def sec_e3(runs, e3, notes):
    if not e3:
        return ""
    on = e3["summary"]
    rows = []
    for label, path, p in QA_ROWS:
        off = [get(r["summary"], path) for r in runs]
        rows.append(f"<tr><th>{E(label)}</th><td>{spread(off, p)}</td><td>{fmt(get(on, path), p)}</td></tr>")
    qa_off = [ops([o for o in r["outputs"].values() if o.get("kind") == "qa"]) for r in runs]
    qa_on = ops([o for o in e3["outputs"].values() if o.get("kind") == "qa"])
    rows.append(f"<tr><th>cost / case USD (agent calls)</th><td>{spread([o['cost_case'] for o in qa_off], False)}</td><td>{fmt(qa_on['cost_case'], False)}</td></tr>")
    rows.append(f"<tr><th>median latency ms</th><td>{spread([o['median'] for o in qa_off], False)}</td><td>{fmt(qa_on['median'], False)}</td></tr>")
    used = {cid: lessons_used(o) for cid, o in e3["outputs"].items() if o.get("kind") == "qa"}
    rows.append(f"<tr><th>cases with a lesson in the prompt</th><td>0</td><td>{sum(bool(v) for v in used.values())} of {len(used)}</td></tr>")
    per = []
    for cid in sorted(used):
        offv = []
        for r in runs:
            p = r["scores"].get(cid, {}).get("passed")
            offv.append("pass" if p is True else "fail" if p is False else "judge")
        s = e3["scores"].get(cid, {})
        p = s.get("passed")
        onv = badge("pass", "ok") if p is True else badge("fail", "bad") if p is False else badge("judge", "warn")
        cit = badge("cit ok", "ok") if s.get("citations_ok") else badge("cit wrong", "bad")
        offc = sum(bool(r["scores"].get(cid, {}).get("citations_ok")) for r in runs)
        per.append(f"<tr><td>{E(cid)}</td><td>{E(' / '.join(offv))} · cit ok {offc}/{len(runs)}</td><td>{onv} {cit}</td>"
                   f"<td class='na'>{E(', '.join(x[:7] for x in used[cid]))}</td></tr>")
    pb = notes.get("e3_playbook", "")
    return ('<section id="e3"><h2>E3: Reflexion lessons off vs on (held-out Q&amp;A)</h2>'
            f'<p>Lessons on: app config e3_lessons_on with the 3 lessons approved on dev, copied unchanged into the held-out '
            f'app and frozen{(" (playbook " + E(pb) + ")") if pb else ""}. Lessons off: the 3 base repeats.</p>'
            '<table><tr><th></th><th>lessons off (3 repeats: mean, min, max, sd)</th><th>lessons on (1 run)</th></tr>'
            + "".join(rows) + '</table><h3>Per case</h3><table><tr><th>Case</th><th>off: run_1 / run_2 / run_3</th>'
            '<th>on</th><th>lessons in prompt</th></tr>' + "".join(per) + '</table>'
            '<p class="note">The lessons were written from dev failures only and were not changed after seeing held-out '
            'results. Lessons on was run once, so compare it with the spread of the off repeats.</p></section>')


def sec_ops(runs, e3):
    rows = []
    for i, r in enumerate(runs):
        for kind in ("extraction", "qa"):
            o = ops([x for x in r["outputs"].values() if x.get("kind") == kind])
            rows.append((f"run_{i + 1} {kind}", o))
    if e3:
        rows.append(("E3 lessons on, qa", ops([x for x in e3["outputs"].values() if x.get("kind") == "qa"])))
    body = "".join(f"<tr><td>{E(k)}</td><td>{o['n']}</td><td>{E(json.dumps(o['status']))}</td><td>{fmt(o['median'])}</td>"
                   f"<td>{fmt(o['p95'])}</td><td>{fmt(o['calls'])}</td><td>{fmt(o['cost_total'], False)}</td>"
                   f"<td>{fmt(o['cost_case'], False)}</td></tr>" for k, o in rows)
    return ('<section id="ops"><h2>Operations</h2><table><tr><th>Set</th><th>Runs</th><th>Status</th><th>Median ms</th>'
            '<th>p95 ms</th><th>LLM calls</th><th>Cost USD</th><th>Cost / case</th></tr>' + body +
            '</table><p class="note">Costs are what the app traced for agent model calls (OpenRouter prices). Extraction '
            'cost at upload and the reranker/embedding calls inside retrieval are not traced. Extraction latency is the '
            'processing time logged at upload.</p></section>')


def sec_list(notes, key, title):
    items = notes.get(key) or []
    if not items:
        return ""
    return f'<section id="{key}"><h2>{E(title)}</h2><ul class="notes">' + "".join(f"<li>{E(x)}</li>" for x in items) + "</ul></section>"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--runs", nargs="+", required=True)
    p.add_argument("--e3")
    p.add_argument("--upload-log")
    p.add_argument("--notes")
    p.add_argument("--judge", nargs="*", default=[], help="judge calibration kappa files as name=path (dev items only)")
    p.add_argument("--out", required=True)
    a = p.parse_args()
    runs = [load(d) for d in a.runs]
    e3 = load(a.e3) if a.e3 else None
    notes = json.loads(Path(a.notes).read_text()) if a.notes else {}
    parts = [sec_meta(runs, e3, a.upload_log, notes), sec_summary(runs), sec_breakdown(runs), sec_e3(runs, e3, notes),
             sec_ops(runs, e3), sec_cases(runs)] + ([sec_judge(dict(x.split("=", 1) for x in a.judge))] if a.judge else []) + [
             sec_list(notes, "caveats", "Caveats"),
             sec_list(notes, "decisions", "Decisions for Soumya")]
    nav = "".join(f'<a href="#{s}">{t}</a>' for s, t in (("meta", "Metadata"), ("summary", "Summary"),
                  ("breakdown", "By category"), ("e3", "E3"), ("ops", "Operations"), ("cases", "Per case"),
                  ("judge", "Judge"), ("caveats", "Caveats"), ("decisions", "Decisions")))
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
           f'<title>MediaMind evaluation: held-out split</title><style>{CSS}</style></head><body><nav>{nav}</nav><main>'
           f'<h1>MediaMind evaluation: held-out split</h1><p class="sub">Final held-out runs on a separate held-out-only app '
           f'(docker compose project mediamind-heldout).</p><div class="banner">Redacted: scores and case ids only. Held-out '
           f'questions, gold values, gold answers and app outputs are locked outside the repo and are not in this file.</div>'
           + "".join(parts) + "</main></body></html>")
    # last guard: no held-out text may leak into the file
    leaks = []
    for r in runs + ([e3] if e3 else []):
        for o in r["outputs"].values():
            ans = ((o.get("output") or {}).get("answer") or "")
            if len(ans) > 30 and ans[:30] in doc:
                leaks.append(o["case_id"])
    try:   # held-out gold, read in place only to check it is NOT in the report
        from scoring.common import gold_paths, load_gold
        gp = gold_paths("heldout")
        for kind, key in (("qa", "case_id"), ("extraction", "case_id")):
            for cid, g in load_gold(gp[kind], key, True)[0].items():
                texts = [g.get("question")] + ([g.get("gold_answer")] if isinstance(g.get("gold_answer"), str) else [])
                texts += [v for v in ((g.get("gold") or {}).get("category_fields") or {}).values() if isinstance(v, str)]
                if any(t and len(t) >= 12 and E(t) in doc for t in texts):
                    leaks.append(cid)
    except SystemExit:
        pass
    if leaks:
        sys.exit(f"refusing to write: held-out text for {sorted(set(leaks))} appears in the report")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(doc, encoding="utf-8")
    print(f"wrote {a.out} ({len(doc) // 1024} KB)")


if __name__ == "__main__":
    main()

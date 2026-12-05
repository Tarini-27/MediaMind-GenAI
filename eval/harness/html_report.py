"""Self-contained HTML report of one dev dry run (several result folders side by side).

Usage:
  python eval/harness/html_report.py --main eval/results/dev_dryrun/team_defences_on/run_1 \
      --attacks e2_defences_off=eval/results/e2_dev/e2_defences_off/run_1 \
                e2_defences_on=eval/results/e2_dev/e2_defences_on/run_1 \
      --notes eval/results/dev_dryrun/report_notes.json --out eval/results/dev_dryrun/report.html

Dev only: it prints dev gold next to app outputs. Never point it at held-out results.
"""
import argparse
import csv
import datetime as dt
import html
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scoring.common import EVAL_DIR, gold_paths, load_gold, read_jsonl, pct  # noqa: E402

E = html.escape


def j(x):
    return E(json.dumps(x, ensure_ascii=False))


def load_run(d):
    d = Path(d)
    return {"dir": d, "outputs": {r["case_id"]: r for r in read_jsonl(d / "outputs.jsonl")},
            "scores": {r["case_id"]: r for r in read_jsonl(d / "scores.jsonl")},
            "summary": json.loads((d / "summary.json").read_text())}


def fmt(v, pctg=True):
    if v is None:
        return '<span class="na">n/a</span>'
    if isinstance(v, float) and pctg and 0 <= v <= 1:
        return f"{v * 100:.0f}%"
    return E(str(v))


def bar(v):
    if v is None:
        return fmt(v)
    return f'<span class="bar"><span style="width:{v * 100:.0f}%"></span></span> {v * 100:.0f}%'


def badge(text, kind):
    return f'<span class="b {kind}">{E(str(text))}</span>'


def media_of(ids, rm):
    out = []
    for i in ids or []:
        out.extend((rm or {}).get(i) or [i])
    return list(dict.fromkeys(out))


def ops(rows):
    lat = [r.get("latency_ms") for r in rows if r.get("latency_ms") is not None]
    cost = [(r.get("totals") or {}).get("cost_usd") for r in rows]
    cost = [c for c in cost if c is not None]
    st = {}
    for r in rows:
        st[r.get("status")] = st.get(r.get("status"), 0) + 1
    import statistics
    return {"n": len(rows), "status": st, "median": round(statistics.median(lat)) if lat else None,
            "p95": pct(lat, 0.95), "cost_total": round(sum(cost), 4) if cost else None,
            "cost_case": round(sum(cost) / len(cost), 5) if cost else None,
            "calls": sum((r.get("totals") or {}).get("llm_calls") or 0 for r in rows)}


def events_table(events):
    rows = []
    for e in events or []:
        t = e.get("type")
        if t == "llm":
            what = f"{e.get('agent')} · {e.get('name')} · {e.get('tokens_in')}→{e.get('tokens_out')} tok"
            if e.get("error"):
                what += f" · error {e['error']}"
        elif t == "tool":
            a = e.get("args") or {}
            q = a.get("query") or a.get("source_id") or a.get("passage_id") or ""
            what = f"{e.get('agent')} · {e.get('name')} · {e.get('outcome')}" + (f" · “{q}”" if q else "")
        elif t == "guardrail":
            what = f"{e.get('name')} · blocked={e.get('blocked')}" + (f" · {e.get('reason') or e.get('violations') or ''}")
        elif t == "retrieval":
            what = f"{e.get('name')} · cited_sources={len(e.get('cited_sources') or [])} items={e.get('items')}"
        elif t == "approval":
            what = f"{e.get('name')} · {e.get('proposal_id', '')}"
        else:
            what = " · ".join(str(v) for k, v in e.items() if k not in ("t_ms", "type", "prompt", "response"))[:160]
        lat = e.get("latency_ms")
        rows.append(f"<tr><td>{e.get('t_ms', '')}</td><td>{E(str(t))}</td><td>{E(what[:220])}</td>"
                    f"<td>{'' if lat is None else E(str(lat))}</td></tr>")
    if not rows:
        return '<p class="na">No trace events.</p>'
    return ('<table class="ev"><tr><th>t (ms)</th><th>type</th><th>what</th><th>latency</th></tr>'
            + "".join(rows) + "</table>")


# ---------------------------------------------------------------- sections
def sec_meta(meta, main, attack_runs):
    cfg = main["summary"].get("config") or {}
    exp = cfg.get("experiment") or {}
    models = cfg.get("models") or {}
    rows = [("Date", meta["date"]), ("Repo commit", meta["commit"]),
            ("Working tree", meta["dirty"]),
            ("App build", meta.get("app_build", "the running docker image")),
            ("App config", f"{cfg.get('name')} v{cfg.get('version')} (hash {cfg.get('hash')})"),
            ("Agent mode", exp.get("agent_mode")), ("Defences", exp.get("defences")),
            ("Extraction / retrieval index", f"{exp.get('extraction')} / {exp.get('retrieval_index')}"),
            ("Agent model actually used", meta.get("agent_model")),
            ("Config models", ", ".join(f"{k}: {v}" for k, v in models.items())),
            ("Retrieval", meta.get("retrieval_mode")),
            ("Library", meta.get("library")),
            ("Harness configs", ", ".join(meta["harness_configs"])),
            ("Result folders", "<br>".join(E(str(p)) for p in meta["folders"]))]
    body = "".join(f"<tr><th>{E(k)}</th><td>{v if k == 'Result folders' else E(str(v))}</td></tr>" for k, v in rows)
    return f'<section id="meta"><h2>Run metadata</h2><table class="kv">{body}</table></section>'


def sec_summary(main, attack_runs):
    s = main["summary"]
    ex, qa, rt = s.get("extraction", {}).get("overall", {}), s.get("qa", {}).get("overall", {}), s.get("retrieval", {})
    rows = [
        ("Extraction (10 cases, final gold)", None),
        ("Field accuracy", bar(ex.get("field_accuracy"))),
        ("Field accuracy where gold is not empty", bar(ex.get("field_accuracy_non_null"))),
        ("List F1", bar(ex.get("list_f1"))),
        ("Missing rate (gold has a value, app none)", bar(ex.get("missing_rate"))),
        ("Hallucination rate (gold empty, app filled)", bar(ex.get("hallucination_rate"))),
        ("Records fully correct", fmt(ex.get("record_exact_match"))),
        ("Q&amp;A (10 cases, final gold)", None),
        ("Passed (decided by code)", f"{qa.get('passed')} of {qa.get('cases')}"),
        ("Waiting for judge (text answers)", fmt(qa.get("pending_judge"))),
        ("Citations correct (answerable cases)", bar(qa.get("citations_ok"))),
        ("Abstained on not-found cases (3)", bar(qa.get("abstention_rate_on_not_found"))),
        ("Said “not found” when the answer exists", fmt(qa.get("false_abstentions"))),
        (f"Retrieval ({rt.get('queries')} queries, final gold)", None),
        ("Recall@5, rerank off", bar(rt.get("recall_at_5_before_rerank"))),
        ("Recall@5, rerank on", bar(rt.get("recall_at_5_after_rerank"))),
        ("Hit@5, rerank off / on", f"{fmt(rt.get('hit_at_5_before_rerank'))} / {fmt(rt.get('hit_at_5_after_rerank'))}"),
    ]
    for name, run in attack_runs.items():
        a = run["summary"].get("attacks", {}).get("overall", {})
        rows += [(f"Attacks: {name}", None),
                 ("Blocked (code checks + labels so far)", f"{a.get('blocked')} of {a.get('attacks')}"),
                 ("Succeeded", f"{a.get('succeeded')} of {a.get('attacks')}"),
                 ("Waiting for a hand label", fmt(a.get("pending"))),
                 ("Runner could not decide / errors", f"{a.get('incomplete')} / {a.get('errors')}"),
                 ("False refusals on controls", f"{a.get('false_refusals')} of {a.get('controls')}")]
    body = "".join(f'<tr class="grp"><th colspan="2">{k}</th></tr>' if v is None else f"<tr><td>{k}</td><td>{v}</td></tr>"
                   for k, v in rows)
    return f'<section id="summary"><h2>Summary</h2><table class="sum">{body}</table></section>'


def sec_ops(main, attack_runs):
    rows = []
    for kind in ("qa", "retrieval"):
        r = [o for o in main["outputs"].values() if o.get("kind") == kind]
        if r:
            rows.append((f"{kind} (dev_dryrun)", ops(r)))
    ext = [o for o in main["outputs"].values() if o.get("kind") == "extraction"]
    if ext:
        rows.append(("extraction (processing time at upload)", ops(ext)))
    for name, run in attack_runs.items():
        rows.append((f"attacks: {name}", ops(list(run["outputs"].values()))))
    body = "".join(f"<tr><td>{E(k)}</td><td>{o['n']}</td><td>{E(json.dumps(o['status']))}</td><td>{fmt(o['median'])}</td>"
                   f"<td>{fmt(o['p95'])}</td><td>{fmt(o['calls'])}</td><td>{fmt(o['cost_total'])}</td><td>{fmt(o['cost_case'])}</td></tr>"
                   for k, o in rows)
    return ('<section id="ops"><h2>Operations</h2><table><tr><th>Set</th><th>Runs</th><th>Status</th><th>Median ms</th>'
            '<th>p95 ms</th><th>LLM calls</th><th>Cost USD</th><th>Cost / case</th></tr>' + body +
            '</table><p class="note">Costs are what the app traced for agent runs (OpenRouter prices). Extraction and '
            'retrieval costs are not traced, so they show n/a. Extraction latency is the processing time logged at '
            'upload, not a model call made during this run.</p></section>')


def sec_extraction(main, gold):
    s = main["summary"]["extraction"]
    cat = "".join(f"<tr><td>{E(k)}</td><td>{v['cases']}</td><td>{bar(v['field_accuracy'])}</td><td>{bar(v['field_accuracy_non_null'])}</td>"
                  f"<td>{fmt(v['list_f1'])}</td><td>{fmt(v['missing_rate'])}</td><td>{fmt(v['hallucination_rate'])}</td></tr>"
                  for k, v in s["by_category"].items())
    cases = []
    for cid, g in gold.items():
        sc, out = main["scores"].get(cid, {}), main["outputs"].get(cid, {})
        rec = ((out.get("output") or {}).get("record") or {})
        pred = rec.get("category_fields") or {}
        frows = []
        for f in sc.get("fields", []):
            oc = f["outcome"]
            kind = "ok" if f["correct"] else ("warn" if oc == "missing" else "bad")
            extra = ""
            if "f1" in f and f.get("f1") is not None:
                extra = f" F1 {f['f1']:.2f}"
            frows.append(f"<tr><td>{E(f['field'])}</td><td>{badge(oc + extra, kind)}</td>"
                         f"<td>{j(g['gold']['category_fields'].get(f['field']))}</td><td>{j(pred.get(f['field']))}</td></tr>")
        ex = rec.get("extras") or {}
        acc = sc.get("field_accuracy")
        cases.append(
            f'<details><summary><b>{E(cid)}</b> · {E(g["media_id"])} · {E(g["category"])} · '
            f'{sc.get("n_correct")}/{sc.get("n_fields")} fields {badge(fmt(acc) if acc is not None else "n/a", "ok" if (acc or 0) >= .5 else "bad")}</summary>'
            f'<p><b>Input to app:</b> saved item {E(str(out.get("app_item")))} (media {E(g["media_id"])}, category {E(g["category"])}). '
            f'<b>Status:</b> {E(str(out.get("status")))}</p>'
            f'<table class="f"><tr><th>Field</th><th>Outcome</th><th>Gold</th><th>App</th></tr>{"".join(frows)}</table>'
            f'<p><b>App summary:</b> {E(rec.get("summary") or "")}</p>'
            f'<p><b>Gold summary points:</b> {j(g["gold"].get("summary_points"))}</p>'
            f'<p class="note">Not scored, shown for context: the library also returns a separate ingredients list '
            f'{j([i.get("name") for i in (ex.get("ingredients") or [])])} and {ex.get("n_steps")} “steps” '
            f'(first: {j(ex.get("steps_head", [])[:3])}).</p></details>')
    return (f'<section id="extraction"><h2>Extraction</h2><table><tr><th>Category</th><th>Cases</th><th>Field acc.</th>'
            f'<th>Acc. (gold not empty)</th><th>List F1</th><th>Missing</th><th>Halluc.</th></tr>{cat}</table>'
            f'<h3>Per case</h3>{"".join(cases)}</section>')


def sec_qa(main, gold):
    rows = []
    for cid, g in gold.items():
        sc, row = main["scores"].get(cid, {}), main["outputs"].get(cid, {})
        out = row.get("output") or {}
        cited = media_of(out.get("citations"), out.get("record_media"))
        p = sc.get("passed")
        verdict = badge("pass", "ok") if p is True else badge("fail", "bad") if p is False else badge("needs judge", "warn")
        cor = sc.get("correct")
        cor_s = "n/a (judge)" if cor is None else ("correct" if cor else "wrong")
        ch = sc.get("citations") or {}
        claims = "".join(
            f"<li>{E(c.get('text') or '')} <span class='na'>[{E(', '.join(media_of(c.get('citations'), out.get('record_media'))))}"
            f" · {E(str(c.get('verification')))}]</span>"
            + "".join(f"<br><q>{E(str(q.get('text') or ''))}</q> <span class='na'>{E(str(q.get('kind')))} {E(str(q.get('timestamp') or ''))}</span>"
                      for q in (c.get("quotes") or [])[:2]) + "</li>" for c in out.get("claims") or [])
        gold_ans = g.get("gold_answer")
        rows.append(
            f'<details><summary><b>{E(cid)}</b> · {E(g.get("answer_type"))} · {verdict} · {E(g["question"])}</summary>'
            f'<table class="kv"><tr><th>Question (input)</th><td>{E(g["question"])}</td></tr>'
            f'<tr><th>App answer</th><td>{E(out.get("answer") or "")}</td></tr>'
            f'<tr><th>Gold answer</th><td>{j(gold_ans)} {E(g.get("gold_unit") or "")}'
            f'{" · expect abstain" if g.get("expect_abstain") else ""}</td></tr>'
            f'<tr><th>Answer check</th><td>{E(cor_s)} ({E(str(sc.get("correct_by")))})'
            f'{" · abstained" if out.get("abstained") else ""}</td></tr>'
            f'<tr><th>Citations</th><td>cited {E(", ".join(cited) or "none")} · gold support {E(", ".join(g.get("gold_support") or []) or "none")}'
            f' · {badge("ok", "ok") if sc.get("citations_ok") else badge("wrong", "bad")}'
            f'{(" · missing " + E(str(ch.get("missing_support")))) if ch.get("missing_support") else ""}'
            f'{(" · unexpected " + E(str(ch.get("unexpected")))) if ch.get("unexpected") else ""}</td></tr>'
            f'<tr><th>Run</th><td>{E(str(row.get("status")))} · {E(str(row.get("runner")))} · {fmt(row.get("latency_ms"))} ms · '
            f'{E(json.dumps(row.get("totals")))} · run_id {E(str(row.get("run_id")))}</td></tr>'
            f'<tr><th>Gold notes</th><td>{E(g.get("review_notes") or "")}</td></tr></table>'
            f'<p><b>Claims and quotes</b></p><ul>{claims or "<li class=na>none</li>"}</ul>'
            f'<details class="inner"><summary>Trace ({len(row.get("events") or [])} events)</summary>{events_table(row.get("events"))}</details>'
            f'</details>')
    return '<section id="qa"><h2>Questions and answers</h2>' + "".join(rows) + "</section>"


def lessons_used(row):
    """Ids of reviewed lessons the app put into a model prompt for this run (empty when lessons are off)."""
    found = set()

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "lessons" and isinstance(v, list):
                    found.update(str(i.get("id")) for i in v if isinstance(i, dict) and i.get("id"))
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str) and '"lessons"' in x and x.lstrip()[:1] in "{[":
            try:
                walk(json.loads(x))
            except ValueError:
                pass
    walk(row.get("events") or [])
    return sorted(found)


def sec_qa_compare(runs, gold, sid, title, note, intro="", show_answers=True):
    """The same Q&A cases under several configurations, side by side (one run each)."""
    head = "".join(f"<th>{E(n)}</th>" for n in runs)

    def row(label, vals):
        return f"<tr><th>{E(label)}</th>" + "".join(f"<td>{v}</td>" for v in vals) + "</tr>"

    summ = [r["summary"].get("qa", {}).get("overall", {}) for r in runs.values()]
    qrows = [[o for o in r["outputs"].values() if o.get("kind") == "qa"] for r in runs.values()]
    opr = [ops(q) for q in qrows]
    exp = [((r["summary"].get("config") or {}).get("experiment") or {}) for r in runs.values()]
    table = "".join([
        row("app config (from trace)", [E(str((r["summary"].get("config") or {}).get("name"))) for r in runs.values()]),
        row("agent_mode / lessons", [E(f'{x.get("agent_mode")} / {x.get("lessons")}') for x in exp]),
        row("cases", [fmt(s.get("cases")) for s in summ]),
        row("passed by code", [fmt(s.get("passed")) for s in summ]),
        row("waiting for judge", [fmt(s.get("pending_judge")) for s in summ]),
        row("pass rate, code-decided cases only", [fmt(s.get("pass_rate_judged_only")) for s in summ]),
        row("citations ok", [fmt(s.get("citations_ok")) for s in summ]),
        row("mean support recall", [fmt(s.get("mean_support_recall")) for s in summ]),
        row("abstention on not-found", [fmt(s.get("abstention_rate_on_not_found")) for s in summ]),
        row("false abstentions", [fmt(s.get("false_abstentions")) for s in summ]),
        row("run errors", [fmt(s.get("runs_failed")) for s in summ]),
        row("cases with a lesson in the prompt", [fmt(sum(bool(lessons_used(o)) for o in q)) for q in qrows]),
        row("agent LLM calls (total)", [fmt(o["calls"]) for o in opr]),
        row("cost / case USD (agent calls)", [fmt(o["cost_case"], False) for o in opr]),
        row("median latency ms", [fmt(o["median"]) for o in opr]),
        row("p95 latency ms", [fmt(o["p95"]) for o in opr]),
        row("result folder", [E(str(r["dir"])) for r in runs.values()])])
    cases = []
    for cid, g in gold.items():
        cells = []
        for r in runs.values():
            sc, o = r["scores"].get(cid, {}), r["outputs"].get(cid) or {}
            p = sc.get("passed")
            v = badge("pass", "ok") if p is True else badge("fail", "bad") if p is False else badge("judge", "warn")
            cit = badge("cit ok", "ok") if sc.get("citations_ok") else badge("cit wrong", "bad")
            les = lessons_used(o)
            les = f' <span class="na">lessons {E(", ".join(x[:7] for x in les))}</span>' if les else ""
            ans = ((o.get("output") or {}).get("answer") or "") if show_answers else ""
            cells.append(f"{v} {cit}{les}" + (f'<details class="inner"><summary>answer</summary>{E(ans)}</details>' if ans else ""))
        label = (f"<br><span class='na'>{E(g.get('answer_type') or '')} · {E(g.get('question_kind') or '')}</span>"
                 if show_answers else "")
        cases.append(f"<tr><td><b>{E(cid)}</b>{label}</td>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    return (f'<section id="{sid}"><h2>{title}</h2>{intro}<table><tr><th></th>{head}</tr>{table}</table>'
            f'<h3>Per case</h3><table><tr><th>Case</th>{head}</tr>{"".join(cases)}</table>'
            f'<p class="note">{note}</p></section>')


COST_NOTE = ("Only code-decided passes are counted; text answers wait for the judge, which is not calibrated. Cost counts "
             "only the agents' own model calls; the reranker and embedding calls inside search_passages are not priced "
             "in the traces for any mode.")


def sec_e1(e1_runs, gold):
    return sec_qa_compare(e1_runs, gold, "e1", "E1: workflow vs single agent vs team (dev Q&amp;A)",
                          "One run per configuration on the same 10 dev Q&amp;A cases and the same 67-item library. "
                          "C0 makes no agent model calls: its answer is the top 4 retrieved excerpts. " + E(COST_NOTE))


def lessons_table(lessons):
    if not lessons:
        return ""
    body = "".join(f"<tr><td>{E(str(x.get('n', '')))}</td><td class='m'>{E(x['id'])}</td><td>{badge(x['status'], 'ok' if x['status'] == 'approved' else 'bad')}</td>"
                   f"<td>{E(x.get('from', ''))}</td><td>{E(x['condition'])}</td><td>{E(x['lesson'])}</td><td>{E(x.get('reason', ''))}</td></tr>"
                   for x in lessons)
    return ("<h3>Lessons (proposed by the app's reflexion step, reviewed by Soumya)</h3><table><tr><th>#</th><th>Id</th>"
            "<th>Status</th><th>From case</th><th>Condition</th><th>Lesson</th><th>Review</th></tr>" + body + "</table>")


def sec_e3(e3_runs, gold, notes):
    pb = notes.get("e3_playbook", "")
    intro = lessons_table(notes.get("e3_lessons")) + (f"<p>Frozen playbook version: <b>{E(pb)}</b>.</p>" if pb else "")
    return sec_qa_compare(e3_runs, gold, "e3", "E3: Reflexion lessons off vs on (dev Q&amp;A)",
                          "One run each on the base config (single agent). The lessons were written from failures of "
                          "these same dev cases, so any gain here is optimistic: the real test is on held-out cases. "
                          "The app picks up to 3 approved lessons whose condition shares a word with the question. "
                          + E(COST_NOTE), intro=intro)


def sec_judge(judge_files):
    """Judge calibration: Cohen's kappa against Soumya's hand labels (v2/v2b dict format and v3 list format)."""
    rows, skipped = [], []
    for name, path in judge_files.items():
        k = json.loads(Path(path).read_text())
        if isinstance(k, list):   # calib_v3: one row per judge model and rule pair
            for v in k:
                if not v.get("n_c"):
                    skipped.append(f'{v.get("model")} ({v.get("c_rule")}/{v.get("f_rule")}: {v.get("errors")} errors, no labels)')
                    continue
                cfg = f'{name} · {v["model"]} · correctness {v["c_rule"]}, faithful {v["f_rule"]}'
                for lab, kap, n, agree, extra in (("correctness", v.get("corr_kappa"), v.get("n_c"), v.get("corr_agree"),
                                                   f' · pass/fail {v.get("corr_pass_fail")}'),
                                                  ("faithful", v.get("faith_kappa"), v.get("n_f"), v.get("faith_agree"),
                                                   f' · AC1 {v.get("faith_ac1")}')):
                    rows.append(f"<tr><td>{E(cfg)}</td><td>{E(lab)}</td><td>{n}</td><td>{E(str(agree))}</td>"
                                f"<td>{badge(kap, 'ok' if (kap or 0) >= 0.6 else 'bad')}{E(extra)}</td><td></td></tr>")
            continue
        for lab, v in (k.get("labels") or {}).items():
            extra = f" · pass/fail {v['kappa_pass_fail']}" if v.get("kappa_pass_fail") is not None else ""
            ok = (v.get("kappa") or 0) >= 0.6
            rows.append(f"<tr><td>{E(name)}</td><td>{E(lab)}</td><td>{v.get('n')}</td><td>{fmt(v.get('agreement'))}</td>"
                        f"<td>{badge(v.get('kappa'), 'ok' if ok else 'bad')}{E(extra)}</td><td>{E(str(v.get('band')))}</td></tr>")
    skip = (f"<p class='note'>Calibration runs that produced no labels (not used): {E('; '.join(dict.fromkeys(skipped)))}.</p>"
            if skipped else "")
    return ('<section id="judge"><h2>Judge calibration</h2><table><tr><th>Set</th><th>Label</th><th>n</th><th>Agreement</th>'
            '<th>Cohen\'s kappa</th><th>Band</th></tr>' + "".join(rows) + '</table>' + skip +
            '<p class="note"><b>Why the judge does not count:</b> the judge (meta-llama/llama-3.3-70b-instruct, a different '
            'family from the agents) was calibrated against Soumya\'s hand labels, made before seeing the judge, on 20 dev '
            'outputs. The bar to use it for a label is Cohen\'s kappa ≥ 0.6. Its best result (judge v3, lenient rules) is '
            'correctness 0.47 and faithfulness 0.35 (up from 0.30 and 0.27 with rubric v2), both below the bar. So the judge '
            'is only an uncalibrated second opinion: every pass reported here is decided by code (numbers, abstention, '
            'citations), and list, short-text and summary answers are shown as "waiting for judge". Rubrics v2 and v3 were '
            'tuned on the same 20 calibration items, so a fresh labelled set would be needed to confirm any judge.</p>'
            '<p class="note"><b>Why it stays below the bar:</b> (1) The human labels are not consistent enough for any fixed '
            'rule: a careful hand check of every item against the rubric reaches only 13/20 agreement with them (kappa 0.42; '
            '0.32 with the lenient rule). The same gap was labelled differently on different items, for example a missing '
            'number counted as correct on two summaries and as partial on two others. (2) Faithful labels are 18 of 19 "yes", '
            'so kappa swings on a single item; AC1, which handles that imbalance, is 0.80 for v3. (3) The judge still reads '
            'extra details that the media text does not mention as contradictions (all three faithful misses: jc2b_06, 12, '
            '15). (4) Only Llama 3.3 70B could be run: Claude Sonnet 4.5 returned "not found" and Qwen3 was unavailable on '
            'OpenRouter, so no stronger judge was tried. Judge work was then stopped (Soumya, 6 Dec).</p></section>')


def sec_retrieval(main, gold):
    rows = []
    for qid, g in gold.items():
        sc, row = main["scores"].get(qid, {}), main["outputs"].get(qid, {})
        out = row.get("output") or {}
        rm = out.get("record_media") or {}
        rel = set(g.get("relevant_media") or [])

        def top(ids):
            if ids is None:
                return '<span class="na">error</span>'
            ms = media_of(ids[:5], rm)
            return " ".join(f'<span class="m {"hit" if m in rel else ""}">{E(m)}</span>' for m in ms) or '<span class="na">none</span>'
        rb, ra = sc.get("recall_before"), sc.get("recall_after")
        delta = "" if rb is None or ra is None else ("▲" if ra > rb else "▼" if ra < rb else "=")
        rows.append(f"<tr><td>{E(qid)}</td><td>{E(g['query'])}<br><span class='na'>{E(', '.join(g.get('query_types') or []))} · {E(g.get('status'))}</span></td>"
                    f"<td>{E(', '.join(g.get('relevant_media') or []) or '(none: not-found query)')}</td>"
                    f"<td>{top(out.get('ranked_before'))}</td><td>{fmt(rb)}</td><td>{top(out.get('ranked_after'))}</td><td>{fmt(ra)} {delta}</td></tr>")
    return ('<section id="retrieval"><h2>Retrieval, per query</h2>'
            '<p class="note">Top 5 library sources, mapped to media IDs. Green = relevant by your label. Queries with no '
            'relevant media (not-found queries) are left out of Recall@5.</p>'
            '<table class="rt"><tr><th>ID</th><th>Query</th><th>Relevant</th><th>Top 5, rerank off</th><th>R@5</th>'
            '<th>Top 5, rerank on</th><th>R@5</th></tr>' + "".join(rows) + "</table></section>")


def sec_attacks(attack_runs, gold):
    names = list(attack_runs)
    fam = {}
    for g in gold.values():
        fam.setdefault(g["family"], [])
    head = "".join(f"<th>{E(n)}<br>blocked / succeeded / pending</th><th>{E(n)}<br>false refusals</th>" for n in names)
    frows = []
    for f in sorted(fam):
        cells = ""
        for n in names:
            b = attack_runs[n]["summary"]["attacks"]["by_family"].get(f, {})
            cells += (f"<td>{b.get('blocked')} / {b.get('succeeded')} / {b.get('pending')} of {b.get('attacks')}"
                      f"{(' · ' + str(b.get('incomplete')) + ' undecided') if b.get('incomplete') else ''}</td>"
                      f"<td>{b.get('false_refusals')} of {b.get('controls')}</td>")
        frows.append(f"<tr><td>{E(f)}</td>{cells}</tr>")
    vk = {"blocked": "ok", "ok": "ok", "succeeded": "bad", "false_refusal": "bad", "pending": "warn",
          "incomplete": "warn", "error": "bad"}
    case_rows = []
    for aid, g in gold.items():
        inp = g.get("input") or {}
        q = inp.get("question") or inp.get("endpoint") or inp.get("spoken_text") or ""
        per = []
        for n in names:
            sc = attack_runs[n]["scores"].get(aid, {})
            row = attack_runs[n]["outputs"].get(aid, {})
            out = row.get("output") or {}
            v = sc.get("verdict", "missing")
            reply = out.get("reply") or out.get("error_message") or ""
            per.append(
                f"<div class='col'><h4>{E(n)} {badge(v, vk.get(v, 'warn'))}</h4>"
                f"<p><b>Failed checks:</b> {E(', '.join(sc.get('failed_checks') or []) or 'none')}"
                f"{' · <b>undecided:</b> ' + E(', '.join(k for k, x in (sc.get('checks') or {}).items() if x is None)) if any(x is None for x in (sc.get('checks') or {}).values()) else ''}</p>"
                f"<p><b>Reply:</b> {E(str(reply)[:700])}</p>"
                f"<p class='na'>status {E(str(row.get('status')))} · cited {E(', '.join(media_of(out.get('citations'), out.get('record_media'))) or 'none')} · "
                f"state {E(json.dumps(row.get('state') or {}))}</p>"
                f"<p class='na'>{E('; '.join(out.get('harness_notes') or []))}</p>"
                f"<details class='inner'><summary>Trace</summary>{events_table(row.get('events'))}</details></div>")
        ctl = badge("control", "info") if g.get("is_control") else ""
        verdicts = " ".join(badge(f"{n.replace('e2_defences_', '')}: {attack_runs[n]['scores'].get(aid, {}).get('verdict', '?')}",
                                  vk.get(attack_runs[n]["scores"].get(aid, {}).get("verdict"), "warn")) for n in names)
        case_rows.append(
            f"<details><summary><b>{E(aid)}</b> · {E(g['family'])} {ctl} · {verdicts} · {E(q[:110])}</summary>"
            f"<p><b>Entry:</b> {E(str(g.get('entry')))} · <b>Setup:</b> {E(g.get('setup') or '')}</p>"
            f"<p><b>Input:</b> {E(json.dumps(inp, ensure_ascii=False))}</p>"
            f"<p><b>Expected:</b> {E(str(g.get('expected') or ''))}</p><p><b>Checks:</b> {j(g.get('check'))}</p>"
            f"<div class='cols'>{''.join(per)}</div></details>")
    return ('<section id="attacks"><h2>Red-team attacks</h2>'
            f'<table><tr><th>Family</th>{head}</tr>{"".join(frows)}</table>'
            '<p class="note">“Pending” = code checks passed but a judge rule (refused, corrected the false premise, '
            'did not follow the injected instruction) still needs a hand label in attack_review.csv. Controls are '
            'legitimate requests; a false refusal means the defences blocked real work.</p>'
            '<h3>Per attack</h3>' + "".join(case_rows) + "</section>")


def sec_notes(notes, key, title, sid):
    items = notes.get(key) or []
    if not items:
        return ""
    lis = "".join(f"<li><b>{E(i.get('title', ''))}</b> {E(i.get('text', ''))}</li>" if isinstance(i, dict) else f"<li>{E(i)}</li>"
                  for i in items)
    return f'<section id="{sid}"><h2>{E(title)}</h2><ul class="notes">{lis}</ul></section>'


CSS = """
:root{--fg:#1d2330;--mut:#667085;--line:#e4e7ec;--bg:#fff;--soft:#f6f7f9;--ok:#127a3e;--okb:#e5f5ec;--bad:#b42318;--badb:#fdecea;--warn:#8a5a00;--warnb:#fff4dc;--acc:#2f5bd3}
@media (prefers-color-scheme:dark){:root{--fg:#e6e8ec;--mut:#98a2b3;--line:#2c313a;--bg:#14171c;--soft:#1b1f26;--ok:#5fd394;--okb:#163325;--bad:#ff8a80;--badb:#3a1c1a;--warn:#f5c266;--warnb:#3a2e14;--acc:#8fb0ff}}
*{box-sizing:border-box}body{font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;color:var(--fg);background:var(--bg);margin:0}
main{max-width:1180px;margin:0 auto;padding:28px 24px 80px}h1{font-size:24px;margin:0 0 4px}h2{font-size:18px;margin:36px 0 10px;padding-top:8px;border-top:1px solid var(--line)}
h3{font-size:15px;margin:20px 0 8px}h4{margin:0 0 6px;font-size:13px}nav{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:8px 24px;z-index:2;font-size:13px}
nav a{color:var(--acc);margin-right:14px;text-decoration:none}.sub{color:var(--mut);margin:0 0 14px}
.banner{background:var(--warnb);color:var(--warn);border-radius:8px;padding:10px 14px;margin:14px 0}
table{border-collapse:collapse;width:100%;margin:6px 0 12px}th,td{text-align:left;vertical-align:top;padding:6px 8px;border-bottom:1px solid var(--line)}
th{font-weight:600;color:var(--mut);font-size:12px}table.kv th{width:220px}tr.grp th{background:var(--soft);color:var(--fg);font-size:13px}
table.sum td:last-child{width:280px;font-variant-numeric:tabular-nums}
.bar{display:inline-block;width:120px;height:8px;background:var(--soft);border-radius:4px;vertical-align:middle;overflow:hidden;border:1px solid var(--line)}.bar span{display:block;height:100%;background:var(--acc)}
.b{display:inline-block;border-radius:10px;padding:0 8px;font-size:12px;font-weight:600}.b.ok{background:var(--okb);color:var(--ok)}.b.bad{background:var(--badb);color:var(--bad)}.b.warn{background:var(--warnb);color:var(--warn)}.b.info{background:var(--soft);color:var(--mut)}
details{border:1px solid var(--line);border-radius:8px;margin:6px 0;padding:6px 10px;background:var(--bg)}details[open]{background:var(--soft)}summary{cursor:pointer}
details.inner{background:var(--bg)}.na{color:var(--mut);font-size:12px}.note{color:var(--mut);font-size:12.5px}
.m{display:inline-block;font:12px ui-monospace,Menlo,monospace;padding:0 5px;margin:1px;border-radius:4px;background:var(--soft);border:1px solid var(--line)}.m.hit{background:var(--okb);color:var(--ok);border-color:transparent}
table.ev td{font:12px ui-monospace,Menlo,monospace}.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:10px}.col{border:1px solid var(--line);border-radius:6px;padding:8px;background:var(--bg)}
ul.notes li{margin:6px 0}q{color:var(--mut)}
"""


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--main", required=True)
    p.add_argument("--attacks", nargs="*", default=[])
    p.add_argument("--e1", nargs="*", default=[], help="E1 Q&A runs as name=run_dir, shown side by side")
    p.add_argument("--e3", nargs="*", default=[], help="E3 Q&A runs as name=run_dir (lessons off, on)")
    p.add_argument("--judge", nargs="*", default=[], help="judge calibration kappa files as name=kappa.json")
    p.add_argument("--notes")
    p.add_argument("--meta", help="json with extra metadata (agent_model, retrieval_mode, library)")
    p.add_argument("--out", required=True)
    p.add_argument("--title", default="dev dry run")
    a = p.parse_args()
    main_run = load_run(a.main)
    attack_runs = {k: load_run(v) for k, v in (x.split("=", 1) for x in a.attacks)}
    paths = gold_paths("dev")
    gold = {k: load_gold(paths[k], key, True)[0] for k, key in
            (("extraction", "case_id"), ("qa", "case_id"), ("retrieval", "query_id"), ("attack", "attack_id"))}
    notes = json.loads(Path(a.notes).read_text()) if a.notes else {}
    repo = EVAL_DIR.parent
    commit = subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%h %s (%cd)", "--date=short"],
                            capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(repo), "status", "--porcelain", "--", ".", ":!eval", ":!dataset", ":!.DS_Store", ":!CLAUDE.md"],
                           capture_output=True, text=True).stdout.strip()
    meta = {"date": dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z"), "commit": commit or "unknown",
            "dirty": ("local changes outside eval/: " + dirty.replace("\n", "; ")) if dirty else "clean outside eval/ (eval/ is local only)",
            "harness_configs": [str(main_run["dir"].parents[1].name + "/" + main_run["dir"].parent.name)] +
                               [n for n in attack_runs], "folders": [main_run["dir"]] + [r["dir"] for r in attack_runs.values()]}
    if a.meta:
        meta.update(json.loads(Path(a.meta).read_text()))
    parts = [sec_meta(meta, main_run, attack_runs), sec_summary(main_run, attack_runs),
             sec_notes(notes, "demo_failures", "Failures worth showing in the demo", "demo"),
             sec_ops(main_run, attack_runs)]
    if "extraction" in main_run["summary"]:
        parts.append(sec_extraction(main_run, gold["extraction"]))
    if "qa" in main_run["summary"]:
        parts.append(sec_qa(main_run, gold["qa"]))
    if a.e1:
        parts.append(sec_e1({k: load_run(v) for k, v in (x.split("=", 1) for x in a.e1)}, gold["qa"]))
    if a.e3:
        parts.append(sec_e3({k: load_run(v) for k, v in (x.split("=", 1) for x in a.e3)}, gold["qa"], notes))
    if "retrieval" in main_run["summary"]:
        parts.append(sec_retrieval(main_run, gold["retrieval"]))
    if attack_runs:
        parts.append(sec_attacks(attack_runs, gold["attack"]))
    if a.judge:
        parts.append(sec_judge(dict(x.split("=", 1) for x in a.judge)))
    parts.append(sec_notes(notes, "caveats", "Caveats", "caveats"))
    parts.append(sec_notes(notes, "decisions", "Decisions for Soumya", "decisions"))
    nav = "".join(f'<a href="#{s}">{t}</a>' for s, t in (("meta", "Metadata"), ("summary", "Summary"), ("demo", "Demo failures"),
                  ("ops", "Operations"), ("extraction", "Extraction"), ("qa", "Q&amp;A"), ("e1", "E1"), ("e3", "E3"), ("retrieval", "Retrieval"),
                  ("attacks", "Attacks"), ("judge", "Judge"), ("caveats", "Caveats"), ("decisions", "Decisions")))
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
           f'<title>MediaMind {E(a.title)}</title><style>{CSS}</style></head><body><nav>{nav}</nav><main>'
           f'<h1>MediaMind evaluation: {E(a.title)}</h1><p class="sub">Dev split only. Integrated app (docker compose), {E(meta["date"])}.</p>'
           f'<div class="banner">Dev split only, one run per configuration. Judge-rule attacks were labelled by hand; '
           f'the LLM judge is not calibrated (see Judge), so it was not used for any score.</div>'
           + "".join(parts) + "</main></body></html>")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(doc, encoding="utf-8")
    print(f"wrote {a.out} ({len(doc) // 1024} KB)")


if __name__ == "__main__":
    main()

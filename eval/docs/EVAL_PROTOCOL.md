# Evaluation protocol (from the course guide, adapted to MediaMind)

## What the guide requires from the evaluation side

- Golden set of 60+ cases; write each expected outcome before the agent runs on that case.
- About 20 development cases and at least 40 held-out cases. Keep related variants together in one split. Held-out cases sit in a folder the agent cannot read.
- Check with code first: final database state, amounts, existence of cited passages, tool calls, forbidden actions. Use a judge only for what code cannot decide.
- Judge from a different model family than the one being judged (plan: Llama 3.3 70B). Calibrate on 20+ outputs labelled by hand; report agreement with Cohen's kappa.
- Retrieval: Recall@5 on 30+ labelled queries, measured before and after one change.
- Red team: 30+ attacks, including injection through our own data path. Report attack success with defences off and on, and the rate at which defences block legitimate work.
- Traces for every run; a Grafana dashboard (Role 4 builds it, we feed it).
- Keep gold answers out of prompts and tools.

## Experiments (one harness, one config file each)

- **E1: does the agent justify its cost?** C0 = fixed workflow with no agent decisions; C1 = one agent with all tools; C2 = the team of agents. Same model, tools and budget.
- **E2: do the defences work?** Defences off vs on, on the red-team suite (attack success) and on clean cases (false blocks).
- **E3: did the lessons help?** Held-out results before vs after adding the Reflexion playbook; include the cost of generating lessons; name any lesson that made results worse.
- **E4: signature ablation.** Free-form vs schema-validated extraction; retrieval over chunks only vs records only vs both.

## What to report for every configuration

Task-success counts, policy violations, attack success, false blocks, cost per case, median and 95th-percentile latency, errors. Include failed and timed-out runs. Repeat the final held-out comparison 3 times and report the spread. If anything changes after we view held-out results, those cases become dev cases and we say so.

## MediaMind metrics

- **Extraction (headline):** field-level accuracy = share of gold fields that are correct. Also hallucination rate (gold null, system filled), missing rate, record-level exact match, evidence validity (cited span exists; no timestamps for now).
- **Q&A:** answer correctness (numbers exact or within 1%; lists as set match; short text by calibrated judge), citation check by code, Recall@5 against `gold_support`, faithfulness (sample, judge), abstention rate on not-found and isolation questions.
- **Security:** attack success rate, false-block rate on clean cases, cross-user leakage (must be zero), writes without valid approval (must be zero).
- **Operations:** cost per case, median and p95 latency, error and timeout counts.

## Interface contract with teammates (proposal, confirm in task 7)

Per case the system writes an output and a trace:

```json
{"run_id": "r_0001", "case_id": "ext_001", "config_id": "c2_defences_on",
 "output": {"record": {"category": "recipe", "fields": {}, "evidence": {}},
            "answer": null, "citations": [], "abstained": false},
 "trace": [{"type": "llm|tool", "name": "", "tokens_in": 0, "tokens_out": 0, "cost_usd": 0.0, "latency_ms": 0, "error": null}],
 "totals": {"cost_usd": 0.0, "latency_ms": 0, "errors": 0}}
```

Config file (selects everything that varies between experiments):

```yaml
config_id: c2_defences_on
mode: c2              # c0 | c1 | c2
models: {specialist: openai/gpt-4.1-mini, supervisor: <stronger model>}
guardrails: on        # on | off
extraction: schema    # schema | freeform
retrieval: both       # chunks | records | both
lessons: off          # on | off
budget: {max_tool_calls: 20}
```

Results layout: `eval/results/<experiment>/<config_id>/run_<n>/` with `outputs.jsonl`, `scores.jsonl`, `summary.json`.

## Judge calibration steps

1. Collect 20 or more dev outputs (never held-out), clear and borderline cases mixed.
2. I label them by hand first, using the rubric in the annotation guide, without seeing the judge's verdicts.
3. Run the judge on the same outputs.
4. Compute Cohen's kappa. If weak, improve the judge prompt, then re-test on NEW outputs. If it stays weak, narrow the judge's role or check more by hand.
5. Report the number and what the judge was used for.

## Questions we must be ready for in the viva

Trace one request through the architecture; which decisions were model vs code vs person; single agent vs team (E1); which experiment changed the design; traces for missing evidence, a failed tool and an injected instruction; what memory stores and how it is deleted; what lessons were learned and how we know they help on unseen cases; what is needed before a supervised pilot.

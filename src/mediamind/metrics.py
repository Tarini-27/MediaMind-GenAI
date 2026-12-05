"""All Prometheus metrics in one place (registered once). Grafana panels and the alerts read these.

Chosen from the monitoring lecture (Key Dashboards & Alerts, p.42; checklist p.45):
  cost over time ............ mediamind_cost_usd_total, mediamind_llm_tokens_total
  task completion rate ...... mediamind_runs_total{status}
  latency P50/95/99 per node  mediamind_step_seconds{agent,kind}  (+ mediamind_run_seconds per run)
  guardrail trip rate ....... mediamind_guardrail_blocks_total{layer} and mediamind_defences_enabled
  tool error rate by tool ... mediamind_tool_calls_total{tool,outcome}
  human correction rate ..... mediamind_approval_decisions_total{action,decision}  (lecture p.9)
  approval timing ........... mediamind_approval_decision_seconds  (security lecture p.45: two-second approvals)
"""
from prometheus_client import Counter, Gauge, Histogram

REQS = Counter("mediamind_requests_total", "Requests", ["endpoint", "outcome"])
LAT = Histogram("mediamind_request_seconds", "Latency", ["endpoint"])
BLOCKS = Counter("mediamind_guardrail_blocks_total", "Guardrail blocks", ["layer"])

RUNS = Counter("mediamind_runs_total", "Runs by mode and final status", ["mode", "status"])
RUN_SECONDS = Histogram("mediamind_run_seconds", "Run latency", ["mode"],
                        buckets=(0.1, 0.25, 0.5, 1, 2, 5, 10, 20, 30, 60, 120))
RUN_COST = Counter("mediamind_cost_usd_total", "Model cost in USD (as reported by the provider)", ["model"])
TOKENS = Counter("mediamind_llm_tokens_total", "LLM tokens", ["model", "direction"])
LLM_CALLS = Counter("mediamind_llm_calls_total", "LLM calls", ["model", "outcome"])
TOOL_CALLS = Counter("mediamind_tool_calls_total", "Tool calls through the hooks", ["tool", "outcome"])

# Latency of each step inside a run, per agent (node) and kind (llm | tool): "find the bottleneck".
STEP_SECONDS = Histogram("mediamind_step_seconds", "Latency of one LLM or tool step", ["agent", "kind"],
                         buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 20, 60))
# 1 = guardrails on. A guardrail-trip rate that drops to zero can mean "no attacks" or "guardrails switched off";
# this gauge tells them apart (the alert fires when it is 0).
DEFENCES = Gauge("mediamind_defences_enabled", "1 if guardrails (experiment.defences) are on, else 0")

# Human in the loop: every proposal, how the person decided, and how long they took.
PROPOSALS = Counter("mediamind_proposals_total", "Write proposals created", ["action"])
DECISIONS = Counter("mediamind_approval_decisions_total", "Human decisions on proposals", ["action", "decision"])
DECISION_SECONDS = Histogram("mediamind_approval_decision_seconds", "Time from proposal to the human decision",
                             ["decision"], buckets=(1, 2, 5, 10, 30, 60, 300, 1800, 3600))

# Create the label combinations the dashboard and alerts divide by, so series exist (at 0) from the first scrape.
for _status in ("ok", "blocked", "error", "timeout"):
    RUNS.labels("ask", _status)
for _layer in ("input_injection", "input_classifier", "input_file", "tool_output_classifier", "output_citation", "approval_signature"):
    BLOCKS.labels(_layer)
for _d in ("approved", "edited", "rejected"):
    DECISION_SECONDS.labels(_d)
    for _a in ("library.save", "library.collect", "library.soft_delete"):
        DECISIONS.labels(_a, _d)

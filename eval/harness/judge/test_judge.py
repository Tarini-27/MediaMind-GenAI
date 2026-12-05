"""Checks for the kappa maths and the judge reply parser. Run: pytest eval/harness/judge -q"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import rubric_text  # noqa: E402
from kappa import analyse, cohen_kappa  # noqa: E402
from run_judge import parse  # noqa: E402


def test_textbook_2x2():
    # 20 yes/yes, 5 yes/no, 10 no/yes, 15 no/no: po=0.70, pe=0.50, kappa=0.40
    a = ["y"] * 25 + ["n"] * 25
    b = ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15
    assert abs(cohen_kappa(a, b, ["n", "y"]) - 0.4) < 1e-9


def test_perfect_and_undefined():
    a = ["correct", "wrong", "partial"]
    assert cohen_kappa(a, a, ["wrong", "partial", "correct"]) == 1
    assert cohen_kappa(["yes"] * 5, ["yes"] * 5, ["no", "yes"]) is None


def test_weighted_equals_plain_for_two_categories():
    a = ["no", "yes", "yes", "no", "yes", "no"]
    b = ["no", "yes", "no", "no", "yes", "yes"]
    assert abs(cohen_kappa(a, b, ["no", "yes"]) - cohen_kappa(a, b, ["no", "yes"], weights="linear")) < 1e-9


def test_weighted_gives_partial_credit():
    cats = ["wrong", "partial", "correct"]
    a = ["correct", "correct", "wrong", "partial", "wrong", "correct"]
    near = ["partial", "correct", "wrong", "partial", "wrong", "correct"]   # off by one step
    far = ["wrong", "correct", "wrong", "partial", "wrong", "correct"]      # off by two steps
    assert cohen_kappa(a, near, cats, "linear") > cohen_kappa(a, far, cats, "linear")


def test_analyse_skips_blanks_and_errors():
    human = {"a": {"correctness": "correct", "faithful": "yes"}, "b": {"correctness": "", "faithful": "no"},
             "c": {"correctness": "Wrong ", "faithful": "no"}}
    judge = {"a": {"correctness": "correct", "faithful": "yes"}, "b": {"correctness": "wrong", "faithful": "no"},
             "c": {"error": "timeout"}}
    r = analyse(human, judge)
    assert r["labels"]["correctness"]["n"] == 1 and r["labels"]["correctness"]["human_blank_or_invalid"] == ["b"]
    assert r["labels"]["faithful"]["n"] == 2 and r["judge_errors"] == ["c"]


def test_parse():
    assert parse('Sure: {"correctness": "Partial", "faithful": "no", "reason": "x"}')["correctness"] == "partial"
    assert parse('{"correctness": "mostly", "faithful": "no"}') is None
    assert parse("no json here") is None


def test_rubric_section_found():
    text = rubric_text()
    assert "correctness" in text and "faithful" in text and "## " not in text

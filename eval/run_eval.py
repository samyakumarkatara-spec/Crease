"""Score the Ask feature against hand-written questions with known answers.

    python -m eval.run_eval --version v1 --version v2
    python -m eval.run_eval --version v2 --model claude-haiku-5-5

Metric (execution accuracy): a prediction is correct when it returns the same
number of rows as the gold query and every gold column appears, value for
value, as some column of the prediction. Column names and extra columns are
ignored, because "Kohli, 9336" and "player=V Kohli, runs=9336, balls=6926"
both answer the question.
"""

from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from pathlib import Path

from api import ask as ask_mod
from api.ask import run_sql

HERE = Path(__file__).parent


def _norm(v):
    if isinstance(v, float):
        return round(v, 1)
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return v


def columns_of(result: dict) -> list[list]:
    rows = result["rows"]
    return [[_norm(r[i]) for r in rows] for i in range(len(result["columns"]))]


def matches(gold: dict, pred: dict) -> bool:
    if len(gold["rows"]) != len(pred["rows"]):
        return False
    pred_cols = columns_of(pred)
    for gcol in columns_of(gold):
        ordered = gcol in pred_cols
        unordered = any(sorted(map(str, gcol)) == sorted(map(str, p)) for p in pred_cols)
        if not (ordered or unordered):
            return False
    return True


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def evaluate(version: str, model: str, questions: list[dict], call=None) -> dict:
    call = call or ask_mod._call_model
    results, by_tag = [], defaultdict(lambda: [0, 0])
    tokens_in = tokens_out = 0
    t0 = time.time()
    for q in questions:
        gold = run_sql(q["gold"])
        usage = {}

        def tracked(system, messages, m):
            out = call(system, messages, m)
            for k in ("input_tokens", "output_tokens"):
                usage[k] = usage.get(k, 0) + out.get("_usage", {}).get(k, 0)
            return out

        pred = ask_mod.ask(q["question"], version=version, model=model, call=tracked)
        ok = "error" not in pred and pred["sql"] is not None and matches(gold, pred)
        tokens_in += usage.get("input_tokens", 0)
        tokens_out += usage.get("output_tokens", 0)
        by_tag[q["tag"]][0] += ok
        by_tag[q["tag"]][1] += 1
        results.append({"id": q["id"], "ok": ok, "question": q["question"], "sql": pred.get("sql"),
                        "error": pred.get("error"), "attempts": pred.get("attempts")})
        print(f"  {'PASS' if ok else 'FAIL'} {q['id']} {q['question']}")
    n = len(questions)
    passed = sum(r["ok"] for r in results)
    return {
        "version": version, "model": model, "accuracy": round(100 * passed / n, 1),
        "passed": passed, "total": n,
        "by_tag": {t: f"{a}/{b}" for t, (a, b) in sorted(by_tag.items())},
        "retries": sum(1 for r in results if (r["attempts"] or 0) > 1),
        "input_tokens": tokens_in, "output_tokens": tokens_out,
        "seconds": round(time.time() - t0, 1), "results": results,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", action="append", default=None, help="prompt version (repeatable)")
    ap.add_argument("--model", default=ask_mod.MODEL)
    ap.add_argument("--questions", type=Path, default=HERE / "questions.jsonl")
    a = ap.parse_args()
    qs = load(a.questions)
    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)
    for v in a.version or ["v2"]:
        print(f"\n== prompt {v} on {a.model} ({len(qs)} questions)")
        r = evaluate(v, a.model, qs)
        (out_dir / f"{v}_{a.model}.json").write_text(json.dumps(r, indent=2, default=str))
        print(json.dumps({k: r[k] for k in r if k != "results"}, indent=2))


if __name__ == "__main__":
    main()

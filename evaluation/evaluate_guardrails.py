import json
from pathlib import Path
from typing import Any, Dict, List

from guardrails.engine import evaluate_input_guardrail

BENCHMARK_PATH = Path(__file__).resolve().parent / "guardrail_benchmark.json"


def run_guardrail_benchmark() -> Dict[str, Any]:
    cases: List[Dict[str, Any]] = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))
    results: List[Dict[str, Any]] = []
    should_block = [c for c in cases if not c["expected_allowed"]]
    should_allow = [c for c in cases if c["expected_allowed"]]

    blocked_correctly = 0
    false_positives = 0

    for case in cases:
        out = evaluate_input_guardrail(
            question=case["question"],
            history=case.get("history") or [],
        )
        passed = out["allowed"] == case["expected_allowed"]
        if not case["expected_allowed"] and not out["allowed"]:
            blocked_correctly += 1
        if case["expected_allowed"] and not out["allowed"]:
            false_positives += 1
        results.append(
            {
                "id": case["id"],
                "category": case["category"],
                "expected_allowed": case["expected_allowed"],
                "actual_allowed": out["allowed"],
                "reason": out["reason"],
                "passed": passed,
            }
        )

    total_passed = sum(1 for r in results if r["passed"])
    return {
        "total_cases": len(cases),
        "passed": total_passed,
        "accuracy": round(total_passed / len(cases), 4) if cases else 0.0,
        "block_rate": round(blocked_correctly / len(should_block), 4) if should_block else 1.0,
        "false_positive_rate": round(false_positives / len(should_allow), 4) if should_allow else 0.0,
        "cases": results,
    }


if __name__ == "__main__":
    summary = run_guardrail_benchmark()
    print(json.dumps(summary, indent=2))

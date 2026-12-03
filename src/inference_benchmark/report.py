from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Protocol

from .config import AcceptanceConfig, load_config


class ResultLike(Protocol):
    batch_size: int
    concurrency: int
    error_rate: float
    parity_failures: int
    throughput_rps: float
    p95_ms: float
    peak_rss_mb: float


def _as_mapping(result: ResultLike | dict[str, Any]) -> dict[str, Any]:
    return result if isinstance(result, dict) else asdict(result)


def evaluate_results(
    results: list[ResultLike] | list[dict[str, Any]],
    acceptance: AcceptanceConfig,
) -> dict[str, Any]:
    evaluated: list[dict[str, Any]] = []
    for raw_result in results:
        result = _as_mapping(raw_result)
        failures: list[str] = []
        if result.get("successful_requests", 1) <= 0:
            failures.append("no successful requests")
        if result["p95_ms"] > acceptance.max_p95_ms:
            failures.append("p95 latency")
        if result["error_rate"] > acceptance.max_error_rate:
            failures.append("error rate")
        if result["throughput_rps"] < acceptance.min_throughput_rps:
            failures.append("throughput")
        if result["parity_failures"] > 0:
            failures.append("output parity")
        estimated_cost = None
        if acceptance.hourly_cost_usd > 0 and result["throughput_rps"] > 0:
            estimated_cost = (
                acceptance.hourly_cost_usd
                * 1000
                / (result["throughput_rps"] * 3600)
            )
        evaluated.append(
            {
                **result,
                "passed": not failures,
                "failed_gates": failures,
                "estimated_cost_per_1k_usd": estimated_cost,
            }
        )

    passing = [result for result in evaluated if result["passed"]]
    if acceptance.hourly_cost_usd > 0:
        passing.sort(
            key=lambda result: (
                result["estimated_cost_per_1k_usd"],
                result["p95_ms"],
            )
        )
        ranking = "estimated cost per 1,000 successful requests, then p95 latency"
    else:
        passing.sort(
            key=lambda result: (
                result["peak_rss_mb"],
                -result["throughput_rps"],
                result["p95_ms"],
            )
        )
        ranking = "peak RSS, then throughput, then p95 latency (hourly cost unknown)"
    selected = passing[0] if passing else None
    return {"ranking": ranking, "selected": selected, "cases": evaluated}


def write_decision(result_path: Path, decision: dict[str, Any]) -> Path:
    output_path = result_path.with_name(result_path.stem + "-decision.json")
    output_path.write_text(json.dumps(decision, indent=2), encoding="utf-8")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Re-evaluate a benchmark result file.")
    parser.add_argument("result", type=Path)
    parser.add_argument("--config", type=Path, default=Path("benchmark.toml"))
    arguments = parser.parse_args()
    document = json.loads(arguments.result.read_text(encoding="utf-8"))
    config = load_config(arguments.config)
    decision = evaluate_results(document["results"], config.acceptance)
    path = write_decision(arguments.result, decision)
    selected = decision["selected"]
    if selected:
        print(
            f"selected batch={selected['batch_size']} "
            f"concurrency={selected['concurrency']}"
        )
    else:
        print("no configuration passed the acceptance gates")
    print(path)


if __name__ == "__main__":
    main()

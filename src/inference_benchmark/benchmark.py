from __future__ import annotations

import argparse
import asyncio
import csv
import json
import math
import platform
import random
import sys
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from .config import BenchmarkConfig, load_config
from .model import MODEL_VERSION, FeatureVector, Prediction, predict_one
from .report import evaluate_results, write_decision

PARITY_TOLERANCE = 1e-9


@dataclass(slots=True)
class RequestResult:
    latency_ms: float
    error: str | None
    parity_failure: bool


@dataclass(slots=True)
class CaseResult:
    batch_size: int
    concurrency: int
    attempted_requests: int
    successful_requests: int
    error_count: int
    parity_failures: int
    error_rate: float
    throughput_rps: float
    p50_ms: float
    p95_ms: float
    peak_rss_mb: float
    elapsed_seconds: float
    model_version: str
    errors: list[str]


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil(percentile * len(ordered)))
    return ordered[rank - 1]


def _record(seed: int, request_index: int, item_index: int) -> FeatureVector:
    rng = random.Random(f"{seed}:{request_index}:{item_index}")
    return FeatureVector(
        record_id=f"r-{request_index:05d}-{item_index:03d}",
        amount=round(rng.uniform(1.0, 5000.0), 2),
        account_age_days=rng.randint(0, 3650),
        velocity_1h=rng.randint(0, 30),
        device_trust=round(rng.random(), 6),
    )


def _payloads(
    seed: int,
    request_count: int,
    batch_size: int,
) -> list[tuple[dict[str, Any], list[Prediction]]]:
    payloads: list[tuple[dict[str, Any], list[Prediction]]] = []
    for request_index in range(request_count):
        records = [_record(seed, request_index, item_index) for item_index in range(batch_size)]
        payloads.append(
            (
                {"records": [asdict(record) for record in records]},
                [predict_one(record) for record in records],
            )
        )
    return payloads


def _validate_response(data: dict[str, Any], expected: list[Prediction]) -> str | None:
    if data.get("model_version") != MODEL_VERSION:
        return f"model version mismatch: {data.get('model_version')!r}"
    actual = data.get("predictions")
    if not isinstance(actual, list) or len(actual) != len(expected):
        return "prediction count mismatch"
    for received, wanted in zip(actual, expected, strict=True):
        if received.get("record_id") != wanted.record_id:
            return f"record ID mismatch for {wanted.record_id}"
        if received.get("label") != wanted.label:
            return f"label mismatch for {wanted.record_id}"
        score = received.get("score")
        if not isinstance(score, (int, float)) or not math.isfinite(score):
            return f"non-finite score for {wanted.record_id}"
        if abs(float(score) - wanted.score) > PARITY_TOLERANCE:
            return f"score mismatch for {wanted.record_id}"
    return None


async def _request(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    payload: dict[str, Any],
    expected: list[Prediction],
) -> RequestResult:
    async with semaphore:
        started = time.perf_counter()
        try:
            response = await client.post("/v1/predict", json=payload)
            latency_ms = (time.perf_counter() - started) * 1000
            response.raise_for_status()
            mismatch = _validate_response(response.json(), expected)
            return RequestResult(latency_ms, mismatch, mismatch is not None)
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            latency_ms = (time.perf_counter() - started) * 1000
            return RequestResult(latency_ms, f"{type(exc).__name__}: {exc}", False)


async def _monitor_memory(
    client: httpx.AsyncClient,
    stop: asyncio.Event,
    samples: list[float],
) -> None:
    while not stop.is_set():
        try:
            response = await client.get("/metrics")
            response.raise_for_status()
            rss_mb = float(response.json()["rss_mb"])
            if math.isfinite(rss_mb) and rss_mb >= 0:
                samples.append(rss_mb)
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            pass
        try:
            await asyncio.wait_for(stop.wait(), timeout=0.05)
        except TimeoutError:
            continue


async def _run_case(
    client: httpx.AsyncClient,
    config: BenchmarkConfig,
    batch_size: int,
    concurrency: int,
) -> CaseResult:
    warmups = _payloads(
        config.workload.seed + 1_000_000,
        config.workload.warmup_requests,
        batch_size,
    )
    for payload, expected in warmups:
        warmup = await _request(client, asyncio.Semaphore(1), payload, expected)
        if warmup.error:
            raise RuntimeError(f"warm-up failed: {warmup.error}")

    payloads = _payloads(
        config.workload.seed,
        config.workload.requests_per_case,
        batch_size,
    )
    semaphore = asyncio.Semaphore(concurrency)
    stop = asyncio.Event()
    memory_samples: list[float] = []
    monitor = asyncio.create_task(_monitor_memory(client, stop, memory_samples))
    started = time.perf_counter()
    results = await asyncio.gather(
        *[
            _request(client, semaphore, payload, expected)
            for payload, expected in payloads
        ]
    )
    elapsed = time.perf_counter() - started
    stop.set()
    await monitor

    successful = [result for result in results if result.error is None]
    errors = [result.error for result in results if result.error is not None]
    latencies = [result.latency_ms for result in successful]
    attempted = len(results)
    return CaseResult(
        batch_size=batch_size,
        concurrency=concurrency,
        attempted_requests=attempted,
        successful_requests=len(successful),
        error_count=len(errors),
        parity_failures=sum(result.parity_failure for result in results),
        error_rate=len(errors) / attempted,
        throughput_rps=len(successful) / elapsed if elapsed > 0 else 0.0,
        p50_ms=_percentile(latencies, 0.50),
        p95_ms=_percentile(latencies, 0.95),
        peak_rss_mb=max(memory_samples, default=0.0),
        elapsed_seconds=elapsed,
        model_version=MODEL_VERSION,
        errors=[error for error in errors[:5] if error is not None],
    )


async def run(config: BenchmarkConfig) -> list[CaseResult]:
    timeout = httpx.Timeout(config.workload.timeout_seconds)
    async with httpx.AsyncClient(base_url=config.server.base_url, timeout=timeout) as client:
        health = await client.get("/health")
        health.raise_for_status()
        if health.json().get("model_version") != MODEL_VERSION:
            raise RuntimeError("server and benchmark model versions do not match")

        results: list[CaseResult] = []
        for batch_size in config.workload.batch_sizes:
            for concurrency in config.workload.concurrency_levels:
                print(f"batch={batch_size} concurrency={concurrency}", flush=True)
                result = await _run_case(client, config, batch_size, concurrency)
                print(
                    f"  p95={result.p95_ms:.2f} ms "
                    f"throughput={result.throughput_rps:.2f} rps "
                    f"errors={result.error_count}",
                    flush=True,
                )
                results.append(result)
        return results


def _write_results(
    output_dir: Path,
    config_path: Path,
    results: list[CaseResult],
) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    json_path = output_dir / f"benchmark-{stamp}.json"
    csv_path = output_dir / f"benchmark-{stamp}.csv"
    serializable = [asdict(result) for result in results]
    document = {
        "captured_at_utc": datetime.now(UTC).isoformat(),
        "config_path": str(config_path),
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
            "processor": platform.processor(),
        },
        "results": serializable,
    }
    json_path.write_text(json.dumps(document, indent=2), encoding="utf-8")
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        fieldnames = [key for key in serializable[0] if key != "errors"]
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in serializable:
            writer.writerow({key: value for key, value in row.items() if key != "errors"})
    return json_path, csv_path


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("benchmark.toml"))
    parser.add_argument("--output-dir", type=Path, default=Path("results"))
    return parser.parse_args()


def main() -> None:
    arguments = _arguments()
    config = load_config(arguments.config)
    try:
        results = asyncio.run(run(config))
    except (httpx.HTTPError, OSError, RuntimeError) as exc:
        raise SystemExit(f"benchmark failed: {exc}") from exc
    json_path, csv_path = _write_results(arguments.output_dir, arguments.config, results)
    decision = evaluate_results(results, config.acceptance)
    decision_path = write_decision(json_path, decision)
    print(f"JSON: {json_path}")
    print(f"CSV: {csv_path}")
    print(f"Decision: {decision_path}")
    if decision["selected"] is None:
        raise SystemExit("no configuration passed the acceptance gates")


if __name__ == "__main__":
    main()

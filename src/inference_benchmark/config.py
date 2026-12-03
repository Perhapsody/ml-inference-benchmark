from __future__ import annotations

import math
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ServerConfig:
    base_url: str


@dataclass(frozen=True, slots=True)
class WorkloadConfig:
    batch_sizes: tuple[int, ...]
    concurrency_levels: tuple[int, ...]
    requests_per_case: int
    warmup_requests: int
    timeout_seconds: float
    seed: int


@dataclass(frozen=True, slots=True)
class AcceptanceConfig:
    max_p95_ms: float
    max_error_rate: float
    min_throughput_rps: float
    hourly_cost_usd: float


@dataclass(frozen=True, slots=True)
class BenchmarkConfig:
    server: ServerConfig
    workload: WorkloadConfig
    acceptance: AcceptanceConfig


def _positive_ints(values: list[int], name: str) -> tuple[int, ...]:
    result = tuple(int(value) for value in values)
    if not result or any(value <= 0 for value in result):
        raise ValueError(f"{name} must contain positive integers")
    return result


def _finite_non_negative(value: float, name: str) -> float:
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be finite and non-negative")
    return result


def load_config(path: Path) -> BenchmarkConfig:
    with path.open("rb") as handle:
        raw = tomllib.load(handle)

    server = ServerConfig(base_url=str(raw["server"]["base_url"]).rstrip("/"))
    workload_raw = raw["workload"]
    acceptance_raw = raw["acceptance"]
    workload = WorkloadConfig(
        batch_sizes=_positive_ints(workload_raw["batch_sizes"], "batch_sizes"),
        concurrency_levels=_positive_ints(
            workload_raw["concurrency_levels"], "concurrency_levels"
        ),
        requests_per_case=int(workload_raw["requests_per_case"]),
        warmup_requests=int(workload_raw["warmup_requests"]),
        timeout_seconds=float(workload_raw["timeout_seconds"]),
        seed=int(workload_raw["seed"]),
    )
    if workload.requests_per_case <= 0:
        raise ValueError("requests_per_case must be positive")
    if workload.warmup_requests < 0:
        raise ValueError("warmup_requests must be non-negative")
    if not math.isfinite(workload.timeout_seconds) or workload.timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be finite and positive")

    acceptance = AcceptanceConfig(
        max_p95_ms=_finite_non_negative(acceptance_raw["max_p95_ms"], "max_p95_ms"),
        max_error_rate=_finite_non_negative(
            acceptance_raw["max_error_rate"], "max_error_rate"
        ),
        min_throughput_rps=_finite_non_negative(
            acceptance_raw["min_throughput_rps"], "min_throughput_rps"
        ),
        hourly_cost_usd=_finite_non_negative(
            acceptance_raw["hourly_cost_usd"], "hourly_cost_usd"
        ),
    )
    if acceptance.max_error_rate > 1:
        raise ValueError("max_error_rate must be between 0 and 1")
    return BenchmarkConfig(server=server, workload=workload, acceptance=acceptance)

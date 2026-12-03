from inference_benchmark.config import AcceptanceConfig
from inference_benchmark.report import evaluate_results


def test_rejects_parity_failure_and_selects_passing_case() -> None:
    gates = AcceptanceConfig(
        max_p95_ms=100,
        max_error_rate=0,
        min_throughput_rps=1,
        hourly_cost_usd=0,
    )
    results = [
        {
            "batch_size": 1,
            "concurrency": 1,
            "error_rate": 0,
            "parity_failures": 1,
            "throughput_rps": 20,
            "p95_ms": 10,
            "peak_rss_mb": 90,
        },
        {
            "batch_size": 4,
            "concurrency": 4,
            "error_rate": 0,
            "parity_failures": 0,
            "throughput_rps": 30,
            "p95_ms": 20,
            "peak_rss_mb": 100,
        },
    ]
    decision = evaluate_results(results, gates)
    assert decision["selected"]["batch_size"] == 4
    assert decision["cases"][0]["failed_gates"] == ["output parity"]

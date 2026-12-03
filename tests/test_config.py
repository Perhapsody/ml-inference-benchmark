from pathlib import Path

import pytest

from inference_benchmark.config import load_config


def test_default_matrix_is_three_by_three() -> None:
    config = load_config(Path("benchmark.toml"))
    assert config.workload.batch_sizes == (1, 4, 16)
    assert config.workload.concurrency_levels == (1, 4, 16)


def test_error_rate_gate_cannot_exceed_one(tmp_path: Path) -> None:
    config_path = tmp_path / "bad.toml"
    config_path.write_text(
        """
[server]
base_url = "http://127.0.0.1:8000"
[workload]
batch_sizes = [1]
concurrency_levels = [1]
requests_per_case = 1
warmup_requests = 0
timeout_seconds = 1
seed = 1
[acceptance]
max_p95_ms = 1
max_error_rate = 1.1
min_throughput_rps = 0
hourly_cost_usd = 0
""",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="between 0 and 1"):
        load_config(config_path)

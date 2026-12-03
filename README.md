# ML Inference Benchmark

A small, reproducible laboratory for answering one deployment question:

> Which batch-size and concurrency configuration meets the latency and correctness gates
> with the best measured efficiency?

This project comes from the practical exercise in the **27 November 2026 MLOps weekly
digest**: benchmark one Python inference endpoint with three batch sizes and three
concurrency levels while recording throughput, p95 latency, errors, and peak memory.

The included endpoint uses a deterministic toy risk model. That keeps the harness runnable
before a real model is available and makes output-parity failures observable.

## What is included

- FastAPI inference endpoint with health and process-memory probes.
- A fixed-seed asynchronous benchmark matrix: batch sizes `1, 4, 16` × concurrency
  `1, 4, 16`.
- Output-parity checks against the same versioned reference model.
- CSV and JSON results with throughput, p50/p95 latency, error rate, parity failures,
  and peak server RSS.
- Acceptance-gate report and an explicit selection rule.
- PowerShell scripts and a Windows GitHub Actions job.

## Windows quick start

Prerequisite: Python 3.11 or newer must be callable as `py` or `python`.

```powershell
cd C:\path\to\ml-inference-benchmark
powershell -ExecutionPolicy Bypass -File .\scripts\bootstrap.ps1
```

Terminal 1:

```powershell
.\scripts\run_server.ps1
```

Terminal 2:

```powershell
.\scripts\run_benchmark.ps1
```

The benchmark writes timestamped files under `results\` and prints the selected
configuration. Run the checks with:

```powershell
.\scripts\check.ps1
```

## Configuration

Edit `benchmark.toml` to change the server URL, matrix, request count, fixed seed, or
acceptance gates. Keep the input seed and request count fixed when comparing server or
model changes.

If `hourly_cost_usd` is non-zero, passing cases are ranked by estimated cost per 1,000
successful requests and then p95 latency. If cost is unknown, they are ranked by peak
RSS, then throughput, then p95 latency. This fallback is a local engineering heuristic,
not a claim that memory alone represents deployment cost.

## Project shape

```text
src/inference_benchmark/
  app.py          HTTP boundary and process metrics
  model.py        deterministic reference model
  config.py       validated TOML configuration
  benchmark.py    controlled workload and result capture
  report.py       acceptance gates and selection rule
tests/            model, API, config, and selection regression tests
scripts/          Windows-first bootstrap, run, and check commands
docs/             experiment contract and measurement definitions
```

## Replace the toy model

Keep the `predict_one()` interface stable, change `MODEL_VERSION`, and add a parity
fixture before replacing the implementation. For a packaged scikit-learn or PyTorch
model, load the fitted preprocessor and model once during application startup rather
than once per request.

## Scope

This is a benchmark skeleton, not a production serving stack. Authentication, tracing,
container packaging, GPU telemetry, and deployment manifests are intentionally deferred
until a real target model and environment exist.

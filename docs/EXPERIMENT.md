# Experiment contract

## Hypothesis

For a fixed model, payload generator, server process, and request count, at least one
batch-size/concurrency pair will satisfy the declared p95-latency, error-rate, throughput,
and output-parity gates. Increasing concurrency should improve throughput only until
queueing becomes dominant.

## Units

- Latency: milliseconds per HTTP request.
- Throughput: successful HTTP requests per second.
- Error rate: failed or invalid requests divided by attempted requests.
- Peak memory: server resident set size in mebibytes, sampled during the measured run.
- Estimated cost: US dollars per 1,000 successful requests, only when hourly cost is set.

## Invariants

- The model version is identical for every case.
- Each batch size uses a fixed-seed payload set; concurrency changes scheduling, not data.
- Warm-up requests are excluded from measurements.
- A response is successful only when its record count, IDs, and scores match the reference.
- Every attempted request is counted as either successful or failed.
- All reported values must be finite and non-negative.

## Representation

One JSON object and one CSV row represent a matrix case. Raw per-request durations are
not retained by default; aggregate percentiles and error samples are retained.

## Error metric

Prediction scores must match the reference implementation within absolute tolerance
`1e-9`. Any mismatch is both a parity failure and a request error.

## Controlled workload

The default workload is 60 measured requests plus 5 warm-ups for each of nine cases:
batch sizes `1, 4, 16` crossed with concurrency `1, 4, 16`, seed `20261202`.
Run the server and client on the same machine with other heavy workloads stopped.

## Decision rule

Reject cases that violate any acceptance gate or produce a parity failure. When hourly
cost is known, select the passing case with the lowest estimated cost per 1,000 successful
requests, breaking ties with p95 latency. Otherwise select the lowest peak RSS, then the
highest throughput, then the lowest p95 latency.

Record OS, Python version, CPU, RAM, model version, commit SHA, and whether the server and
client shared a machine before treating results as comparable.

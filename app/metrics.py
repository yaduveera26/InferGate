from prometheus_client import (
    Counter,
    Histogram,
    Gauge
)

REQUESTS = Counter(
    "infergate_requests_total",
    "Total gateway requests",
    ["status"]
)

CACHE_REQUESTS = Counter(
    "infergate_rcache_equests_total",
    "Cache lookup outcomes",
    ["result"]
)

LATENCY = Histogram(
    "infergate_request_duration_seconds",
    "End-to-end request duration",
    buckets=(
        0.005, 0.01, 0.025, 0.05,
        0.1, 0.25, 0.5, 1,
        2, 5, 10, 30, 60, 120, 180
    )
)

QUEUE_SIZE = Gauge(
    "inference_queue_size",
    "Number of waiting inference jobs"
)

INFERENCE_CALLS = Counter(
    "infergate_inference_calls_total",
    "Actual inference calls attempted"
)

INFERENCE_LATENCY = Histogram(
    "infergate_inference_duration_seconds",
    "Backend inference duration",
    buckets = (
        0.1, 0.5, 1, 2, 5, 10, 30, 60, 120
    )
)
# InferGate — Asynchronous LLM Inference Gateway

A lightweight LLM inference gateway designed to improve inference efficiency, regulate concurrent workloads and provide measurable system performance on commodity hardware.

## Overview

InferGate sits between client applications and an LLM inference backend. It implements response caching, atomic distributed rate limiting, bounded request scheduling, in-flight request deduplication and observability.

## Architecture

```mermaid
flowchart TD
    A[Clients] --> B[FastAPI Gateway]
    B --> C[Redis Token Bucket]
    C --> D{Cache Hit?}
    D -->|Yes| H[Return Response]
    D -->|No| E[Single Flight Deduplication]
    E --> F[Bounded Inference Queue]
    F --> G[Ollama Worker]
    G --> I[Redis Cache Write]
    I --> H
    B --> J[Prometheus Metrics]
```

## Features

- Asynchronous HTTP request processing
- Redis-backed response caching with TTL
- Atomic token bucket rate limiting using Lua
- Bounded FIFO inference scheduling
- Configurable inference worker concurrency
- Process-local single-flight request deduplication
- Request and backend timeouts
- Prometheus-compatible metrics
- Automated concurrency and cache tests
- Docker Compose deployment
- Locust load testing

## Technology Stack

Python, FastAPI, asyncio, Redis, Lua, Ollama, HTTPX, Prometheus, Pytest, Locust and Docker.

## Quick Start

```bash
docker compose up -d redis ollama

docker compose exec ollama \
  ollama pull qwen2.5:0.5b

docker compose up -d --build gateway
```

Verify service readiness:

```bash
curl http://localhost:8000/ready
```

Generate a response:

```bash
curl http://localhost:8000/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Explain distributed systems."}'
```

Interactive API documentation is available at `http://localhost:8000/docs`.

## API Endpoints

| Endpoint | Method | Purpose |
|---|---|---|
| /health | GET | Liveness |
| /ready | GET | Dependency readiness |
| /generate | POST | LLM inference |
| /metrics | GET | Prometheus metrics |

## Performance Evaluation

The benchmark compares unique cache-miss requests against prewarmed cache-hit requests.

| Metric | Cache miss | Cache hit |
|---|---|---|
| P50 latency | Pending | Pending |
| P95 latency | Pending | Pending |
| P99 latency | Pending | Pending |
| Successful throughput | Pending | Pending |

Run the benchmark:

```bash
python benchmarks/benchmark.py
```

Run the load test:

```bash
locust -f benchmarks/locustfile.py \
  --host http://localhost:8000
```

## Testing

With Redis running locally:

```bash
python -m pytest -v
```

Tests cover cache key generation, cache persistence, concurrent rate limiting, request deduplication and bounded queue behavior.

## Engineering Trade-offs

- Exact-match caching prioritizes correctness over semantic cache hit rate.
- Redis Lua scripting provides atomic rate limiter updates.
- Bounded queues prevent unlimited outstanding inference workloads.
- Single-flight coordination is process-local.
- Non-streaming inference simplifies response caching.
- A small quantized model supports CPU-only experimentation.

## Limitations

This is a single-node engineering prototype, not a production-ready multi-tenant inference service. Authentication, distributed scheduling, streaming responses, tenant isolation and advanced GPU scheduling are future improvements.

## Roadmap

- Semantic caching
- Streaming inference using SSE
- Distributed request coordination
- Multi-model routing
- Dynamic batching
- OpenTelemetry tracing
- Kubernetes deployment
- GPU inference integration using vLLM
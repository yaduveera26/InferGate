import asyncio
import uuid

import pytest
import pytest_asyncio

from redis.asyncio import Redis

from app.config import settings
from app.schemas import GenerateRequest
from app.cache import ResponseCache
from app.rate_limiter import RateLimiter

from app.inference import (
    InferenceScheduler,
    QueueFullError
)


class FakeInferenceClient:

    def __init__(self):
        self.calls = 0

    async def generate(self, request):

        self.calls += 1

        await asyncio.sleep(0.05)

        return f"Response: {request.prompt}"


@pytest_asyncio.fixture
async def redis_client():

    client = Redis.from_url(
        settings.redis_url,
        decode_responses=True
    )

    await client.ping()

    yield client

    await client.aclose()


def test_cache_key_is_deterministic():

    request = GenerateRequest(prompt="Hello")

    assert (
        ResponseCache.create_key(request)
        == ResponseCache.create_key(request)
    )


def test_different_parameters_change_key():

    first = GenerateRequest(
        prompt="Hello",
        max_tokens=32
    )

    second = GenerateRequest(
        prompt="Hello",
        max_tokens=64
    )

    assert (
        ResponseCache.create_key(first)
        != ResponseCache.create_key(second)
    )


@pytest.mark.asyncio
async def test_cache_roundtrip(redis_client):

    cache = ResponseCache(redis_client)

    key = f"infergate:test:{uuid.uuid4()}"

    try:

        await cache.set(key, "Hello")

        assert await cache.get(key) == "Hello"

    finally:

        await redis_client.delete(key)


@pytest.mark.asyncio
async def test_rate_limiter(
    redis_client,
    monkeypatch
):

    monkeypatch.setattr(
        settings,
        "rate_limit_capacity",
        2
    )

    monkeypatch.setattr(
        settings,
        "rate_limit_refill",
        0.01
    )

    limiter = RateLimiter(redis_client)

    client_id = str(uuid.uuid4())

    try:

        results = await asyncio.gather(
            *[
                limiter.allow(client_id)
                for _ in range(10)
            ]
        )

        assert sum(results) == 2

    finally:

        await redis_client.delete(
            f"infergate:rate:{client_id}"
        )


@pytest.mark.asyncio
async def test_request_deduplication():

    client = FakeInferenceClient()

    scheduler = InferenceScheduler(client)

    await scheduler.start()

    request = GenerateRequest(prompt="Hello")

    try:

        results = await asyncio.gather(
            *[
                scheduler.submit(
                    request,
                    "same-key"
                )
                for _ in range(10)
            ]
        )

        assert len(results) == 10
        assert client.calls == 1

    finally:

        await scheduler.close()


@pytest.mark.asyncio
async def test_queue_backpressure(monkeypatch):

    monkeypatch.setattr(
        settings,
        "max_queue_size",
        1
    )

    client = FakeInferenceClient()

    scheduler = InferenceScheduler(client)

    request = GenerateRequest(prompt="Hello")

    # No workers started, so the queue stays full.
    first = asyncio.create_task(
        scheduler.submit(request)
    )

    await asyncio.sleep(0)

    try:

        with pytest.raises(QueueFullError):

            await scheduler.submit(request)

    finally:

        await scheduler.close()

        await asyncio.gather(
            first,
            return_exceptions=True
        )
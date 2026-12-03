
import asyncio
import httpx

from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response

from redis.asyncio import Redis
from redis.exceptions import RedisError

from prometheus_client import (
    generate_latest,
    CONTENT_TYPE_LATEST
)

from app.config import settings
from app.schemas import (
    GenerateRequest,
    GenerateResponse
)

from app.cache import ResponseCache
from app.rate_limiter import RateLimiter

from app.inference import (
    InferenceClient,
    InferenceScheduler,
    QueueFullError
)

from app.metrics import (
    REQUESTS,
    CACHE_REQUESTS,
    LATENCY,
    QUEUE_SIZE
)


@asynccontextmanager
async def lifespan(app: FastAPI):

    redis = Redis.from_url(
        settings.redis_url,
        decode_responses=True
    )

    client = InferenceClient()
    scheduler = InferenceScheduler(client)

    app.state.redis = redis
    app.state.cache = ResponseCache(redis)
    app.state.limiter = RateLimiter(redis)
    app.state.scheduler = scheduler

    await scheduler.start()

    try:
        yield

    finally:
        await scheduler.close()
        await client.close()
        await redis.aclose()


app = FastAPI(
    title="InferGate",
    version="1.0.0",
    description="Asynchronous LLM inference gateway",
    lifespan=lifespan
)


@app.middleware("http")
async def observe_requests(request, call_next):

    if request.url.path != "/generate":
        return await call_next(request)

    start = perf_counter()
    status = 500

    try:

        response = await call_next(request)
        status = response.status_code

        return response

    finally:

        REQUESTS.labels(
            status=str(status)
        ).inc()

        LATENCY.observe(
            perf_counter() - start
        )


@app.get("/health")
async def health():

    return {
        "status": "alive",
        "service": settings.app_name
    }


@app.get("/ready")
async def readiness():

    try:

        await app.state.redis.ping()

        async with httpx.AsyncClient(
            timeout=3
        ) as client:

            response = await client.get(
                f"{settings.ollama_url}/api/tags"
            )

            response.raise_for_status()

            models = response.json()["models"]

            available = any(
                model["name"] == settings.model_name
                for model in models
            )

            if not available:
                raise RuntimeError(
                    "Configured model unavailable"
                )

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Backend unavailable"
        )

    return {"status": "ready"}


@app.get("/metrics")
async def metrics():

    QUEUE_SIZE.set(
        app.state.scheduler.queue.qsize()
    )

    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST
    )


@app.post(
    "/generate",
    response_model=GenerateResponse
)
async def generate(
    body: GenerateRequest,
    request: Request
):

    start = perf_counter()

    client_id = (
        request.client.host
        if request.client
        else "unknown"
    )

    try:

        allowed = await app.state.limiter.allow(
            client_id
        )

        if not allowed:

            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded",
                headers={"Retry-After": "1"}
            )

        cacheable = (
            settings.cache_enabled
            and body.temperature == 0
        )

        key = None

        if cacheable:

            key = app.state.cache.create_key(body)

            cached = await app.state.cache.get(key)

            if cached is not None:

                CACHE_REQUESTS.labels(
                    result="hit"
                ).inc()

                return GenerateResponse(
                    response=cached,
                    model=settings.model_name,
                    cached=True,
                    latency_ms=round(
                        (perf_counter() - start) * 1000,
                        2
                    )
                )

            CACHE_REQUESTS.labels(
                result="miss"
            ).inc()

        else:

            CACHE_REQUESTS.labels(
                result="bypass"
            ).inc()

        result = await asyncio.wait_for(
            app.state.scheduler.submit(
                body,
                key
            ),
            timeout=settings.request_timeout
        )

        if cacheable:

            await app.state.cache.set(
                key,
                result
            )

        return GenerateResponse(
            response=result,
            model=settings.model_name,
            cached=False,
            latency_ms=round(
                (perf_counter() - start) * 1000,
                2
            )
        )

    except QueueFullError:

        raise HTTPException(
            status_code=503,
            detail="Inference queue is full",
            headers={"Retry-After": "2"}
        )

    except (
        asyncio.TimeoutError,
        httpx.TimeoutException
    ):

        raise HTTPException(
            status_code=504,
            detail="Inference deadline exceeded"
        )

    except httpx.HTTPError:

        raise HTTPException(
            status_code=502,
            detail="Inference backend error"
        )

    except RedisError:

        raise HTTPException(
            status_code=503,
            detail="Redis unavailable"
        )

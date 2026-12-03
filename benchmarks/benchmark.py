import asyncio
import math
import statistics
import uuid

from collections import Counter
from time import perf_counter

import httpx


URL = "http://localhost:8000/generate"

TOTAL_REQUESTS = 20
CONCURRENCY = 4


def percentile(values, p):

    ordered = sorted(values)

    index = max(
        0,
        math.ceil(p * len(ordered)) - 1
    )

    return ordered[index]


async def run_benchmark(mode):

    semaphore = asyncio.Semaphore(CONCURRENCY)

    latencies = []
    statuses = Counter()
    cache_hits = 0

    run_id = uuid.uuid4().hex

    shared_prompt = (
        f"Run {run_id}: "
        "Explain Redis in one sentence."
    )

    async with httpx.AsyncClient(
        timeout=190
    ) as client:

        async def send(i):

            nonlocal cache_hits

            async with semaphore:

                if mode == "cold":

                    prompt = (
                        f"Run {run_id}, request {i}: "
                        "Explain Redis in one sentence."
                    )

                else:
                    prompt = shared_prompt

                start = perf_counter()

                try:

                    response = await client.post(
                        URL,
                        json={
                            "prompt": prompt,
                            "temperature": 0,
                            "max_tokens": 32
                        }
                    )

                    statuses[response.status_code] += 1

                    if response.status_code == 200:

                        latencies.append(
                            (perf_counter() - start)
                            * 1000
                        )

                        if response.json()["cached"]:
                            cache_hits += 1

                except httpx.HTTPError:

                    statuses["network_error"] += 1

        if mode == "warm":

            warmup = await client.post(
                URL,
                json={
                    "prompt": shared_prompt,
                    "temperature": 0,
                    "max_tokens": 32
                }
            )

            warmup.raise_for_status()

        started = perf_counter()

        await asyncio.gather(
            *[
                send(i)
                for i in range(TOTAL_REQUESTS)
            ]
        )

        elapsed = perf_counter() - started

    print(f"\nMode: {mode}")
    print(f"Statuses: {dict(statuses)}")
    print(f"Duration: {elapsed:.2f}s")

    print(
        f"Successful throughput: "
        f"{len(latencies) / elapsed:.2f} req/s"
    )

    print(
        f"Cache hits: {cache_hits}/{TOTAL_REQUESTS}"
    )

    if latencies:

        print(
            f"Mean: {statistics.mean(latencies):.2f} ms"
        )

        for p in [0.50, 0.95, 0.99]:

            print(
                f"P{int(p * 100)}: "
                f"{percentile(latencies, p):.2f} ms"
            )


async def main():

    await run_benchmark("cold")
    await run_benchmark("warm")


if __name__ == "__main__":
    asyncio.run(main())
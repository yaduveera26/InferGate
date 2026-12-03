import httpx
from app.config import settings
import asyncio
from dataclasses import dataclass
from app.metrics import (
    INFERENCE_CALLS,
    INFERENCE_LATENCY
)

class InferenceClient:
    def __init__(self):
        self.client = httpx.AsyncClient(
            base_url = settings.ollama_url,
            timeout = settings.inference_timeout
        )

    async def generate(self,request):
        payload = {
            "model": settings.model_name,
            "prompt": request.prompt,
            "stream": False,
            "options": {
                "temperature": request.temperature,
                "num_predict": request.max_tokens,
                "seed": request.seed
            }
        }
        INFERENCE_CALLS.inc()

        with INFERENCE_LATENCY.time():
            response = await self.client.post(
                "/api/generate",
                json = payload
            )

        response.raise_for_status()

        return response.json()["response"]

    async def close(self):
        await self.client.aclose()

class QueueFullError(Exception):
    pass

@dataclass
class Job:
    request: object
    future: asyncio.Future


class InferenceScheduler:

    def __init__(self,client):

        self.client = client

        self.queue = asyncio.Queue(
            maxsize = settings.max_queue_size
        )

        self.workers = []
        self.inflight = {}

    async def start(self):

        for _ in range(settings.max_concurrent_requests):

            worker = asyncio.create_task(self.worker())

            self.workers.append(worker)

    async def worker(self):

        while True:

            job = await self.queue.get()

            try:
                if job.future.cancelled():
                    continue

                result = await self.client.generate(job.request)

                if not job.future.done():
                    job.future.set_result(result)

            except asyncio.CancelledError:

                if not job.future.done():
                    job.future.cancel()

                raise
            except Exception as exc:
                if not job.future.done():
                    job.future.set_exception(exc)

            finally:
                self.queue.task_done()

    async def submit(self,request,key=None):

        if key and key in self.inflight:

            return await asyncio.shield(
                self.inflight[key]
            )

        loop = asyncio.get_running_loop()

        future = loop.create_future()

        try:

            self.queue.put_nowait(
                Job(request, future)
            )

        except asyncio.QueueFull:

            raise QueueFullError()

        if key:
            self.inflight[key] = future

        def cleanup(completed):

            if key:
                self.inflight.pop(key, None)

            #Consume exceptions even if all callers have disconnected or timed out.
            if not completed.cancelled():
                completed.exception()
        
        future.add_done_callback(cleanup)

        return await asyncio.shield(future)

    async def close(self):

        for worker in self.workers:
            worker.cancel()

        await asyncio.gather(
            *self.workers,
            return_exceptions=True
        )

        while not self.queue.empty():

            job = self.queue.get_nowait()

            if not job.future.done():
                job.future.cancel()

            self.queue.task_done()
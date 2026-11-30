from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI

from app.inference import InferenceClient
from app.schemas import GenerateRequest

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.inference = InferenceClient()

    yield

    await app.state.inference.close()

app = FastAPI(lifespan = lifespan)

@app.get("/health")
async def health():
    return {"status": "healthy"}

@app.post("/generate")
async def generate(request: GenerateRequest):

    start = perf_counter()

    result = await app.state.inference.generate(request)

    return {
        "response" : result,
        "latency_ms": round((perf_counter()-start)*1000,2)
    }
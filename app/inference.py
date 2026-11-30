import httpx
from app.config import settings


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

        response = await self.client.post(
            "/api/generate",
            json = payload
        )

        response.raise_for_status()

        return response.json()["response"]

    async def close(self):
        await self.client.aclose()
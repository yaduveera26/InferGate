import hashlib
import json
from redis.asyncio import Redis
from app.config import settings

class ResponseCache:

    def __init__(self,redis:Redis):
        self.redis = redis

    @staticmethod
    def create_key(request):

        payload = {
            "version":1,
            "model": settings.model_name,
            **request.model_dump()
        }

        serialized = json.dumps(
            payload,
            sort_keys=True
        )

        digest = hashlib.sha256(
            serialized.encode()
        ).hexdigest()

        return f"infergate:cache:{digest}"
    
    async def get(self,key):
        return await self.redis.get(key)

    async def set(self,key,response):
        return await self.redis.set(key,response,ex=settings.cache_ttl)
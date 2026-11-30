from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    app_name: str = "InferGate"

    ollama_url: str = "http://localhost:11434"
    redis_url: str = "redis://localhost:6379/0"

    model_name: str = "qwen2.5:0.5b"

    cache_ttl: int = 3600 # 1 hour

    rate_limit_capacity: int = 60
    rate_limit_refill: float = 1.0 # 1 token per second

    max_concurrent_requests:int = 1
    max_queue_size: int = 10

    inference_timeout: float = 120.0
    request_timeout: float = 180.0

    cache_enabled: bool = True

settings = Settings()


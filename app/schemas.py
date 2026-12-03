from pydantic import BaseModel, Field

class GenerateRequest(BaseModel):
    prompt: str = Field(
        min_length=1,
        max_length=8000
    )

    temperature: float = Field(
        default=0.0,
        ge=0.0,
        le=2.0
    )

    max_tokens: int = Field(
        default=64,
        ge=1,
        le=512
    )

    seed: int =42

class GenerateResponse(BaseModel):
    response: str
    model: str
    cached: bool
    latency_ms: float


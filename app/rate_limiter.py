from app.config import settings

TOKEN_BUCKET_SCRIPT = """
local key = KEYS[1]

local capacity = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])

local redis_time = redis.call('TIME')

local now = tonumber(redis_time[1]) + tonumber(redis_time[2]) / 1000000

local bucket = redis.call('HMGET', key, 'tokens', 'timestamp')

local tokens = tonumber(bucket[1]) or capacity

local last = tonumber(bucket[2]) or now

local elapsed = math.max(0, now-last)

tokens = math.min(capacity, tokens + elapsed * refill_rate)

local allowed = 0

if tokens >= 1 then
    tokens = tokens - 1
    allowed = 1
end

redis.call('HSET', key,'tokens',tokens,'timestamp',now)

redis.call('EXPIRE',key, math.ceil(capacity/refill_rate) + 1)

return allowed
"""

class RateLimiter:

    def __init__(self,redis):
        self.redis = redis

    async def allow(self, client_id):

        key = f"infergate:rate:{client_id}"

        result = await self.redis.eval(
            TOKEN_BUCKET_SCRIPT,
            1,
            key,
            settings.rate_limit_capacity,
            settings.rate_limit_refill
        )
        return bool(result)
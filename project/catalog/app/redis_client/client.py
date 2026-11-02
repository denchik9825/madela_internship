import os
import redis.asyncio as aioredis

redis = aioredis.from_url(url= os.environ['REDIS_URL'], decode_responses=True)



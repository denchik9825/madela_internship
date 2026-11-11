import time
import asyncio

import httpx
from tenacity import stop_after_attempt, retry, retry_if_exception_type,wait_exponential

class CircuitBreakerOpen(Exception):
    pass

class CircuitBreaker:
    def __init__(self, failures=3, recovery=10):
        self.failures = failures
        self.recovery = recovery
        self.fail_count = 0
        self.opened_at = None

    async def call(self, func, *args, **kwargs):
        if self.opened_at is not None:
            if time.monotonic() - self.opened_at < self.recovery:
                raise CircuitBreakerOpen("цепь открыта, запрос не отправляем")
            self.opened_at = None
            self.fail_count = 0

        try:
            result = await func(*args, **kwargs)
        except Exception:
            self.fail_count += 1
            if self.fail_count >= self.failures:
                self.opened_at = time.monotonic()
                print("предохранитель открылся")
            raise
        self.fail_count = 0
        return result

@retry(stop=stop_after_attempt(3),wait=wait_exponential(multiplier=0.5, max=2),retry=retry_if_exception_type(httpx.HTTPError),reraise=True)
async def get(client, url):
    response = await client.get(url, timeout=2)
    print("статус:", response.status_code)
    response.raise_for_status()
    return response

async def main():
    breaker = CircuitBreaker(failures=3, recovery=10)
    url ="https://httpbin.org/status/500"
    async with httpx.AsyncClient() as client:
        print("Успешный запрос")
        await breaker.call(get, client, "https://example.com")
        print()
        for attempt in range(1, 5):
            print(f"запрос, {attempt}")
            try:
                await breaker.call(get, client,url)
            except Exception as e:
                print(f"Ошибка: {type(e).__name__}")
            print()

if __name__ == "__main__":
    asyncio.run(main())
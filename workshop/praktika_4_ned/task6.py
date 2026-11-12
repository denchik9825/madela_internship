import asyncio
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor

import aiohttp
import httpx
import requests

URL = "https://example.com/"
N = 30
WORKERS = 10


def run_requests(n, workers):
    with requests.Session() as session:
        session.get(URL, timeout=10)

        def fetch(_):
            return session.get(URL, timeout=10).status_code

        start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(fetch, range(n)))
        return time.perf_counter() - start


async def httpx_work(n, workers):
    limits = httpx.Limits(max_connections=workers)
    async with httpx.AsyncClient(limits=limits, timeout=10) as client:
        await client.get(URL)
        await asyncio.gather(*(client.get(URL) for _ in range(n)))


def run_httpx(n, workers):
    start = time.perf_counter()
    asyncio.run(httpx_work(n, workers))
    return time.perf_counter() - start


async def aiohttp_work(n, workers):
    connector = aiohttp.TCPConnector(limit=workers)
    async with aiohttp.ClientSession(connector=connector) as session:
        async with session.get(URL) as response:
            await response.read()

        async def fetch():
            async with session.get(URL) as response:
                await response.read()
                return response.status

        await asyncio.gather(*(fetch() for _ in range(n)))


def run_aiohttp(n, workers):
    start = time.perf_counter()
    asyncio.run(aiohttp_work(n, workers))
    return time.perf_counter() - start


def mem_requests(n, workers):
    tracemalloc.start()
    run_requests(n, workers)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return peak / 1024 / 1024


def mem_httpx(n, workers):
    tracemalloc.start()
    run_httpx(n, workers)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return peak / 1024 / 1024


def mem_aiohttp(n, workers):
    tracemalloc.start()
    run_aiohttp(n, workers)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return peak / 1024 / 1024


def main():
    with requests.Session() as session:
        session.get(URL, timeout=10)
    asyncio.run(httpx_work(1, 1))
    asyncio.run(aiohttp_work(1, 1))

    requests_time = run_requests(N, WORKERS)
    httpx_time = run_httpx(N, WORKERS)
    aiohttp_time = run_aiohttp(N, WORKERS)

    requests_mem = mem_requests(N, WORKERS)
    httpx_mem = mem_httpx(N, WORKERS)
    aiohttp_mem = mem_aiohttp(N, WORKERS)

    print(f"Запросов: {N}, одновременно: {WORKERS}")
    print(f"requests: {requests_time:.2f} сек, память {requests_mem:.1f} МБ")
    print(f"httpx: {httpx_time:.2f} сек, память {httpx_mem:.1f} МБ")
    print(f"aiohttp: {aiohttp_time:.2f} сек, память {aiohttp_mem:.1f} МБ")


if __name__ == "__main__":
    main()

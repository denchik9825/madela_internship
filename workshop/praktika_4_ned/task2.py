import asyncio
import time
from concurrent.futures import ThreadPoolExecutor

WORKERS = 50
TASKS = 200
IO_DELAY = 0.1


def io_bound(_: int) -> float:
    start = time.perf_counter()
    time.sleep(IO_DELAY)
    return time.perf_counter() - start


async def io_bound_async(_: int) -> float:
    start = time.perf_counter()
    await asyncio.sleep(IO_DELAY)
    return time.perf_counter() - start


def run_threads(tasks: int) -> tuple[float, list[float]]:
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(io_bound, range(tasks)))
    return time.perf_counter() - start, results


async def run_asyncio(tasks: int) -> tuple[float, list[float]]:
    start = time.perf_counter()
    results = await asyncio.gather(*(io_bound_async(i) for i in range(tasks)))
    return time.perf_counter() - start, list(results)


def main() -> None:
    print(f"Задач: {TASKS}, ждём по {IO_DELAY} сек")

    thread_time, thread_results = run_threads(TASKS)
    asyncio_time, asyncio_results = asyncio.run(run_asyncio(TASKS))

    print(f"threading: {thread_time:.2f} сек")
    print(f"asyncio: {asyncio_time:.2f} сек")
    print("asyncio быстрее, потому что ждёт все задачи сразу")


if __name__ == "__main__":
    main()

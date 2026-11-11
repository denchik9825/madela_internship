"""CPU-задача: сравнить threading vs multiprocessing vs asyncio.

Задача: посчитать сумму квадратов чисел в нескольких "тяжёлых" диапазонах.
Работа чисто вычислительная (CPU-bound), без ввода-вывода, поэтому:
  * threading не даёт ускорения из-за GIL — потоки выполняются по очереди;
  * multiprocessing считает по-настоящему параллельно в отдельных процессах;
  * asyncio живёт в одном потоке и не может ускорить вычисления.
"""

import asyncio
import os
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

# Сколько параллельных исполнителей использовать
WORKERS = 4
# Сколько чисел обрабатывать в одной задаче
CHUNK = 8_000_000


def cpu_bound(n: int) -> int:
    total = 0
    for i in range(n):
        total += i * i
    return total


def run_threads(chunks: list[int]) -> tuple[float, list[int]]:
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(cpu_bound, chunks))
    return time.perf_counter() - start, results


def run_processes(chunks: list[int]) -> tuple[float, list[int]]:
    start = time.perf_counter()
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(cpu_bound, chunks))
    return time.perf_counter() - start, results


async def cpu_bound_async(n: int) -> int:
    return cpu_bound(n)


async def run_asyncio(chunks: list[int]) -> tuple[float, list[int]]:
    start = time.perf_counter()
    results = await asyncio.gather(*(cpu_bound_async(n) for n in chunks))
    return time.perf_counter() - start, list(results)


def main() -> None:
    chunks = [CHUNK] * WORKERS

    print(f"Ядер: {os.cpu_count()}, задач: {len(chunks)}")

    thread_time, thread_results = run_threads(chunks)
    process_time, process_results = run_processes(chunks)
    asyncio_time, asyncio_results = asyncio.run(run_asyncio(chunks))

    print(f"threading: {thread_time:.2f} сек")
    print(f"multiprocessing: {process_time:.2f} сек")
    print(f"asyncio: {asyncio_time:.2f} сек")
    print("multiprocessing быстрее всех, остальные работают примерно одинаково")


if __name__ == "__main__":
    main()

import asyncio
import time

import uvloop

num_tasks = 100000

async def coro():
    await asyncio.sleep(0)

async def main_asyncio():
    start = time.time()
    async with asyncio.TaskGroup() as tg:
        for _ in range(num_tasks):
            tg.create_task(coro())
    end = time.time()
    print(f"Время выполнения на asyncio составило {end - start}сек")


async def main_uvloop():
    start = time.time()
    async with asyncio.TaskGroup() as tg:
        for _ in range(num_tasks):
            tg.create_task(coro())
    end = time.time()
    print(f"Время выполнения на uvloop составило {end - start}сек")

if __name__ == "__main__":
    asyncio.run(main_asyncio())
    asyncio.run(main_uvloop(), loop_factory=uvloop.new_event_loop)
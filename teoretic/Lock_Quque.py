import asyncio
import random

counter = 0
lock = asyncio.Lock()

async def increment(name: str, n: int):
    global counter
    for i in range(n):
        async with lock:
            current = counter
            await asyncio.sleep(0)
            counter = current + 1
    print(f"{name} завершил инкремент")

async def main():
    global counter
    counter = 0
    task1 = asyncio.create_task(increment(f"Task 1", 1000))
    task2 = asyncio.create_task(increment(f"Task 2", 1000))
    await asyncio.gather(task1, task2)
    print("Ожидаемый результат: 2000")
    print("Фактический результат", counter)


async def fetch(url: str, sem: asyncio.Semaphore) -> str:
    async with sem:
        print(f"Начинаем запрос: {url}")
        # имитация времени запроса
        await asyncio.sleep(0.5 + random.random())
        print(f"Завершаем запрос: {url}")
        return f"ответ для {url}"


async def main1() -> None:
    sem = asyncio.Semaphore(3) # не больше 3 одновременных запросов

    urls = [f"https://example.com/{i}" for i in range(10)]

    tasks = [asyncio.create_task(fetch(url, sem)) for url in urls]

    results = await asyncio.gather(*tasks)
    print("Получено ответов:", len(results))


async def worker(name: str, start_event: asyncio.Event) -> None:
    print(f"{name}: жду сигнала старта")
    await start_event.wait()
    print(f"{name}: стартовал, выполняю работу")
    await asyncio.sleep(1)
    print(f"{name}: работа завершена")


async def main3() -> None:
    start_event = asyncio.Event()

    workers = [
        asyncio.create_task(worker("Рабочий 1", start_event)),
        asyncio.create_task(worker("Рабочий 2", start_event)),
        asyncio.create_task(worker("Рабочий 3", start_event)),
    ]

    print("main: выполняем подготовку...")
    await asyncio.sleep(2)
    print("main: даём сигнал старта всем рабочим")
    start_event.set()

    await asyncio.gather(*workers)
    print("main: все рабочие завершили работу")


async def producer(queue: asyncio.Queue, count:int) -> None:
    for i in range(count):
        await asyncio.sleep(random.random())
        print(f"Производетль кладем задачу {i}")
        await queue.put(i)

    print("Все задачи поставлены кладем маркеры окончания")
    consumers_count = 3
    for _ in range(consumers_count):
        await queue.put(None)

async def consumer(name:str, queue: asyncio.Queue[int|None]) -> None:
    while True:
        item = await queue.get()
        if item is None:
            print(f"{name} получил маркер окончания")
            queue.task_done()
            break
        print(f"{name} обрабатываю задачу {item}")
        await asyncio.sleep(1)
        queue.task_done()

async def main4():
    queue = asyncio.Queue()
    prod = asyncio.create_task(producer(queue, 10))
    consumers = [
        asyncio.create_task(consumer("Рабочий1", queue)),
        asyncio.create_task(consumer("Рабочий2", queue)),
        asyncio.create_task(consumer("Рабочий3", queue))
    ]
    await prod
    await queue.join()
    await asyncio.gather(*consumers)
    print("Все задачи обработаны, потребители завершены")


if __name__ == "__main__":
    asyncio.run(main4())



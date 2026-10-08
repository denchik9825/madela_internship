import asyncio

async def main():
    print("Программа запущена")

#with asyncio.Runner() as runner:
#     runner.run(main())

async def fetch_data(id, delay):
    await asyncio.sleep(delay)
    if id == 2:
        raise ValueError("Ошибка в задаче 2")
    return f"Данные{id}"

async def main2():
    try:
        async with asyncio.TaskGroup() as tg:
            task1 = tg.create_task(fetch_data(1, 1))
            task2 = tg.create_task(fetch_data(2, 0.5))
            task3 = tg.create_task(fetch_data(3, 2))
    except ExceptionGroup as eg:
        print(f"Поймали группу исключений, {eg}")
    print("Группа завершила работу")

# if __name__ == "__main__":
#     asyncio.run(main2())

async def fast_coro():
    return 42

async def main3():
    loop = asyncio.get_event_loop()
    loop.set_task_factory(asyncio.eager_task_factory)
    task = asyncio.create_task(fast_coro())
    print(task.result())

asyncio.run(main3())
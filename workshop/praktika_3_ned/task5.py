import asyncio




async def corutine(id:int ,delay:int)->str:
    await asyncio.sleep(delay)
    if id  == 2:
        raise ValueError(f"Ошибка в задаче {id}")
    elif id == 3:
        raise TimeoutError(f"Время на обработку задачи истекло")
    return f"Данные {id}"
async def main():
    try:
        async with asyncio.TaskGroup() as tg:
            task1 = tg.create_task(corutine(1,2))
            task2 = tg.create_task(corutine(3,3))
            task3 = tg.create_task(corutine(3,4))

    except* ValueError as e:
        print(e)
    except* TimeoutError as te:
        print(te.exceptions)

asyncio.run(main())
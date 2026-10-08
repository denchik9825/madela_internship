import asyncio

async def devision_task(x, y, delay):
    await asyncio.sleep(delay)
    if y == 0:
        raise ZeroDivisionError(f"Деление на 0 запрещено")
    if x <0:
        raise ValueError(f"У вас отрицательный x")
    return x/y

async def main():
    print("Старт задач")
    results = await asyncio.gather(
        devision_task(2,1,1),
        devision_task(2,0,2),
        devision_task(-1, 2, 1),
        return_exceptions=True
    )

    print("Результаты:")
    for index, erors in enumerate(results, start=1):
        if isinstance(erors, Exception):
            print(f"{index}: {erors}")
        else:
            print(f"Задача {index}: завершилась успешно")

asyncio.run(main())
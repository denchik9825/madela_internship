import asyncio


async def task1():
    print("Таска 1 начала свое выполнение")
    await asyncio.sleep(4)

async def main():
    task = asyncio.create_task(task1())
    print(task)
    result = await asyncio.wait_for(task, 2)
    print(result)

asyncio.run(main())
async def main2():
    try:
        async with asyncio.timeout(5):
            res = await task1()
            print(res)
    except asyncio.TimeoutError:
        print("Ошибка")

asyncio.run(main2())
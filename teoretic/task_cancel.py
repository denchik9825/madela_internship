import asyncio

async def worker(n):
    print("начали", n)
    await asyncio.sleep(3)
    print("Это не будет напечатано")

async def main():
    try:
        task1 = asyncio.create_task(worker(1))
        task2 = asyncio.create_task(worker(2))
        await task1
        # await asyncio.sleep(2)
        # task1.cancel()
        # result = await task1
        # result = await task2
        # print(result)
    except asyncio.CancelledError as e:
        print("Ошибка перехвтилась", e)
asyncio.run(main())
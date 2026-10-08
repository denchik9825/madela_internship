import asyncio


async def rep1():
    print("Засыпаю на 2 сек")
    await asyncio.sleep(2)

async def rep2():
        print("Засыпаю на 3 секунды")
        await asyncio.sleep(3)

async def main():
    print("Запускаю 2 задачт")
    result = asyncio.gather(rep1(), rep2())
    tasks = [
        asyncio.create_task(rep1()),
        asyncio.create_task(rep2())
    ]
    done, pending = await asyncio.wait(tasks, timeout=5)
    print(result)
    print(done)
    await asyncio.sleep(5)

asyncio.run(main())

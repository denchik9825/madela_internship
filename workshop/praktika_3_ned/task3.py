import asyncio

async def worker_loop():
    print("Воркер начал работу")
    await asyncio.sleep(3)
    print("Это сообщение не будет показано")

async def main():
    try:
        task = asyncio.create_task(worker_loop())
        res = await asyncio.wait_for(task, 2)
        print(res)
    except asyncio.TimeoutError:
        print("Задача превысила время ожидания")
        if not task.done():
            task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            print("Задача удалена из EVENT LOOP")

asyncio.run(main())
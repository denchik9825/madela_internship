# import asyncio
#
# async def async_counter(stop:int):
#     for i in range(1, stop+1):
#         await asyncio.sleep(1)
#         yield i
#
# async def main():
#     print("Начинаем итерацию")
#     async for i in async_counter(5):
#         print(i)
#     print("Цикл завершен")
#
# if __name__ == "__main__":
#     asyncio.run(main())

import asyncio


async def data_worker(worker_id: int, queue: asyncio.Queue):
    """Фоновый воркер, который бесконечно ждет элементы из очереди"""
    try:
        while True:
            # Спим и ждем, пока в очереди появится элемент
            item = await queue.get()

            print(f"  [Воркер {worker_id}] Извлек из очереди и обрабатывает: {item}")
            await asyncio.sleep(0.5)  # Имитируем долгую работу

            # Сообщаем очереди, что один элемент успешно обработан
            queue.task_done()
    except asyncio.CancelledError:
        # Этот блок сработает, когда мы вызовем w.cancel() в конце программы
        print(f"  [Воркер {worker_id}] Корректно завершил свою работу.")


async def main():
    # Создаем очередь
    queue = asyncio.Queue()

    # 🟢 Исправлено: Запускаем пул из 2 воркеров в фоновом режиме
    workers = [asyncio.create_task(data_worker(i, queue)) for i in range(1, 3)]

    # Наполняем очередь тестовыми задачами
    print("[Главный поток] Наполняем очередь 5 задачами...")
    for task_num in range(1, 6):
        await queue.put(f"Задача №{task_num}")

    print("[Главный поток] Очередь заполнена. Ждем, пока воркеры всё обработают...")

    # Блокируем главный поток и ждем, пока воркеры вызовут task_done() для каждого элемента
    await queue.join()
    print("[Главный поток] Очередь пуста!")

    # Принудительно останавливаем бесконечных воркеров
    print("[Главный поток] Останавливаем фоновых воркеров...")
    for w in workers:
        w.cancel()

    # Даем воркерам завершить работу и поймать CancelledError
    await asyncio.gather(*workers, return_exceptions=True)
    print("[Главный поток] Программа полностью завершена.")


if __name__ == "__main__":
    asyncio.run(main())
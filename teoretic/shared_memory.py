from multiprocessing import Process, shared_memory
import numpy as np


def worker_task(name):
    # Подключаемся к уже существующему блоку памяти
    existing_shm = shared_memory.SharedMemory(name=name)

    # Создаем массив numpy, который использует эту память
    shared_array = np.ndarray((5,), dtype=np.int64, buffer=existing_shm.buf)

    # Что-то меняем
    shared_array[:] = shared_array * 2

    print(f"Процесс-помощник: Обновил данные в памяти.")
    existing_shm.close()  # Важно закрыть доступ, но не удалять!


if __name__ == "__main__":
    # 1. Создаем блок памяти для 5 целых чисел (8 байт каждое)
    shm = shared_memory.SharedMemory(create=True, size=40)

    # 2. Создаем массив поверх этой памяти
    data = np.ndarray((5,), dtype=np.int64, buffer=shm.buf)
    data[:] = [1, 2, 3, 4, 5]

    print(f"Исходные данные: {data}")

    # 3. Запускаем другой процесс
    p = Process(target=worker_task, args=(shm.name,))
    p.start()
    p.join()

    # 4. Проверяем результат
    print(f"Данные после обработки: {data}")

    # 5. Очистка — ОБЯЗАТЕЛЬНО!
    shm.close()  # Закрываем доступ в текущем процессе
    shm.unlink()  # Удаляем сам блок памяти из системы
import multiprocessing as mp
import time
from multiprocessing import shared_memory

N = 100_000


def queue_writer(queue, n):
    for i in range(n):
        queue.put(i)


def queue_reader(queue, n):
    total = 0
    for _ in range(n):
        total += queue.get()


def shm_writer(shm, n, ready):
    data = memoryview(shm.buf).cast("q")
    for i in range(n):
        data[i] = i
    ready.set()
    data.release()


def shm_reader(shm, n, ready):
    ready.wait()
    data = memoryview(shm.buf).cast("q")
    total = 0
    for i in range(n):
        total += data[i]
    data.release()


def run_queue(n):
    queue = mp.Queue()
    writer = mp.Process(target=queue_writer, args=(queue, n))
    reader = mp.Process(target=queue_reader, args=(queue, n))

    start = time.perf_counter()
    writer.start()
    reader.start()
    writer.join()
    reader.join()
    return time.perf_counter() - start


def run_shared_memory(n):
    shm = shared_memory.SharedMemory(create=True, size=n * 8)
    ready = mp.Event()

    writer = mp.Process(target=shm_writer, args=(shm, n, ready))
    reader = mp.Process(target=shm_reader, args=(shm, n, ready))

    start = time.perf_counter()
    writer.start()
    reader.start()
    writer.join()
    reader.join()
    elapsed = time.perf_counter() - start

    shm.close()
    shm.unlink()
    return elapsed


def main():
    print(f"Передаём {N} чисел")

    queue_time = run_queue(N)
    shm_time = run_shared_memory(N)

    print(f"multiprocessing.Queue: {queue_time:.2f} сек")
    print(f"SharedMemory: {shm_time:.2f} сек")
    print(f"SharedMemory быстрее в {queue_time / shm_time:.1f} раз")


if __name__ == "__main__":
    main()

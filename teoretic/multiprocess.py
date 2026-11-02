import time
import multiprocessing

# def heavy_calc(n):
#     print(f"Процесс считает для n= {n}")
#     total = sum(i * i for i in range(n))
#     return total
#
# if __name__ == '__main__':
#     p1 = multiprocessing.Process(target=heavy_calc, args=(10000000, ))
#     p2 = multiprocessing.Process(target=heavy_calc, args=(10000000, ))
#     p1.start()
#     p2.start()
#     p1.join()
#     p2.join()
#     print("Оба процесса завершены")

def producer(q: multiprocessing.Queue):
    for i in range(5):
        q.put(f"f-item {i}")
        time.sleep(1)
    q.put(None)

def consumer(q: multiprocessing.Queue):
    while True:
        item = q.get()
        if item is None:
            break
        print(f"consuming item {item}")

if __name__ == '__main__':
    q = multiprocessing.Queue()
    prod = multiprocessing.Process(target=producer, args=(q,))
    cons  = multiprocessing.Process(target=consumer, args=(q,))
    prod.start()
    cons.start()
    prod.join()
    cons.join()
    print("Все процессы завершены")

import multiprocessing

def heavy_square(x):
    # имитация тяжёлых вычислений, нагружающих CPU
    return sum(i * i for i in range(x * 100_000))

if __name__ == "__main__":
    with multiprocessing.Pool(processes=4) as pool:
        results = pool.map(heavy_square, range(1, 9))
    print(results)
import time
from functools import wraps

def timeit(func):
    @wraps(func)
    def inner(*args, **kwargs):
        start = time.time()
        result = func(*args, **kwargs)
        end = time.time()
        result_time = end - start
        print(f"Функция {func.__name__}, выполнилась за {result_time}сек ")
        return result
    return inner

@timeit
def main(max: int):
    return[i for i in range(0, max)]

if __name__ == "__main__":
    main(100000000)
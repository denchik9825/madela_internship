import time
from typing import Callable
from urllib import request

import requests


def deco(func):
    def wrapper(*args, **kwargs):
        return func(*args, **kwargs)
    return wrapper

@deco
def my_func():
    print("Hello World")

my_func()

import functools

def timing_decorator(func):
    @functools.wraps(func) # Сохраняет метаданные оригинальной функции
    def wrapper(*args, **kwargs):
        start_time = time.time()
        result = func(*args, **kwargs)
        end_time = time.time()
        time_stand = end_time - start_time
        print(f"Функция {func.__name__} выполнялась {time_stand:.4f} секунд")
        return result
    return wrapper

@timing_decorator
def my_func():
    time.sleep(1)
my_func()

def retry_decorator(retry:int, delay:int):
    def wrapper(func: Callable):
        @functools.wraps(func)
        def inner(*args, **kwargs):
            counter = 1
            while counter <= retry:
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if retry == counter:
                        raise e
                    time.sleep(delay)
                    print(counter)
                    counter += 1
            raise RuntimeError("Непредвиденный выход из цикла попыток")
        return inner
    return wrapper

@retry_decorator(3, 1)
def my_fync():
    response = requests.get("https://www.baidu1.com", timeout=3)

    return response.text


if __name__ == "__main__":
    print("=== Старт проверки работы декоратора ===")
    try:
        result = my_fync()
        print(f"\n[УСПЕХ] Результат работы: {result}\n")
    except Exception as final_error:
        print(f"\n[КРАХ] Программа поймала финальное исключение: {final_error}\n")
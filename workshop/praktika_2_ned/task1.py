import time
from functools import wraps
import  requests


def retry_deco(retries:int, delay:int):
    def deco(func):
        @wraps(func)
        def inner(*args, **kwargs):
            nonlocal retries
            while retries >0:
                try:
                    print(retries)
                    retries -= 1
                    return func(*args, **kwargs)
                except Exception as e:
                    if retries == 0:
                        raise e
                    time.sleep(delay)

            raise RuntimeError("Неожиданный выход из цикла")
        return inner
    return deco

@retry_deco(3,2)
def main():
    response = requests.get("https://www.baidu.com", timeout=3)
    print(response.status_code)
    return response.text

if __name__ == "__main__":
    result = main()
    print(result)


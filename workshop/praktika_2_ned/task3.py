import signal
from functools import wraps

class TimeOutException(Exception):
    pass

def signal_deco(timeout: int = 5):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):

            def signal_handler(signal, frame):
                raise TimeOutException(
                    f"[TimeOut] Функция {func.__name__}, была принудительно остановлена, так как превышен лимит на выполнение функции в {timeout}сек"
                )
            old_handler = signal.signal(signal.SIGALRM, signal_handler)

            signal.alarm(timeout)
            try:
                return func(*args, **kwargs)
            finally:
                signal.alarm(0)

                signal.signal(signal.SIGALRM, old_handler)
        return wrapper
    return decorator

@signal_deco(timeout=5)
def main():
    print("Тут имитация тяжёлых и долгих вычислений")
    while True:
        pass


if __name__ == "__main__":
    try:
        main()
    except TimeOutException as e:
        print(e)

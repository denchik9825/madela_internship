import datetime

class MyContextManager:
    def __init__(self, name):
        self.name = name
        self.start_time = None
    def __enter__(self):
        print(f"Начал выполнение блока {self.name}")
        self.start_time = datetime.datetime.now()
        return self.name
    def __exit__(self, exc_type, exc_val, exc_tb):
        end_time = datetime.datetime.now()
        time_diff = end_time - self.start_time
        print(f"Блок {self.name}, выполнился за {time_diff}сек")
        if exc_type is not None:
            print(f"Во время операции произошла ошибка {exc_type.__name__}, значение {exc_val}")
            return False
        return True

with MyContextManager("Очень сложная операция") as context:
    total = sum(i for i in range(1, 101))
    print(total)

try:
    with MyContextManager("Опасный код с делением на ноль"):
        print("Сейчас что-то пойдет не так...")
        error_trigger = 1 / 0
except ZeroDivisionError:
    print("Ошибка была успешно перехвачена в основном коде программы.")



class MyIterator:
    def __init__(self, max:int):
        self.max:int = max
        self.a:int = 0
        self.b:int = 1
    def __iter__(self):
        return self
    def __next__(self)->int:
        if self.a > self.max:
            raise StopIteration
        current = self.a
        self.a, self.b = self.b, self.a + self.b
        return current
for i in MyIterator(100):
    print(i)
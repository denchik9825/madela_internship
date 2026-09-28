import datetime
import logging

console_logger = logging.getLogger("task1_logger")
console_logger.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
stream_handler = logging.StreamHandler()
stream_handler.setFormatter(formatter)
console_logger.addHandler(stream_handler)


class MyContextManager:
    """Класс контекстный менеджер, который инициализирует название задачи в поле name,
        выводит время выполнения задачи контекстным менеджером,
        а также перехватывает ошибки и выводит их в консоль с помощью логгера.

    """
    def __init__(self, name):
        self.name = name
        self.start_time = None

    def __enter__(self):
        console_logger.info("Программа начала выполнение")
        self.start_time = datetime.datetime.now()
        return self.name

    def __exit__(self, exc_type, exc_val, exc_tb):
        end_time = datetime.datetime.now()
        time_diff = end_time - self.start_time
        # // TODO: использовать loggin (INFO) вместо print 
        console_logger.info(f"Блок {self.name}, выполнился за {time_diff}сек")
        if exc_type is not None:
            # // TODO: использовать loggin (ERROR) вместо print 
            console_logger.error(f"Во время операции произошла ошибка {exc_type.__name__}, значение {exc_val}")
            return False
        return True

with MyContextManager("Очень сложная операция") as context:
    total = sum(i for i in range(1, 101))
    console_logger.debug(total)
    # // TODO: использовать loggin (DEBUG) вместо print 

# try:
#     with MyContextManager("Опасный код с делением на ноль"):
#         print("Сейчас что-то пойдет не так...")
#         error_trigger = 1 / 0
# except ZeroDivisionError as e:
#    console_logger.error(e)
#    raise e
#

class MyIterator:
    """Класс итератор, который принимает максимальное значение max,
        и выводит числа Фибоначчи, вмещающиеся в максимально число

    """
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
    
    
# // TODO: использовать if __name__ == '__main__' для запуска
if __name__ == '__main__':
    for i in MyIterator(100):
        console_logger.debug(i)
    
# // TODO: прочитать про отсупы в питон коде и код стайл PEP8 (https://pythonworld.ru/osnovy/pep-8-rukovodstvo-po-napisaniyu-koda-na-python.html)
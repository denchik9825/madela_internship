import logging
from logging.handlers import RotatingFileHandler
# Создаем формат: [Время] | УРОВЕНЬ | Файл:Строка | Сообщение
logger = logging.getLogger("test_log")
logger.setLevel(logging.DEBUG)
formatter = logging.Formatter(
    fmt='[%(asctime)s] | %(levelname)-8s | %(filename)s:%(lineno)d | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)
console_handler.setLevel(logging.INFO)

file_handler = RotatingFileHandler(filename='test_log.log', maxBytes=1024, backupCount=5, encoding='utf-8')
file_handler.setFormatter(formatter)
file_handler.setLevel(logging.DEBUG)

logger.addHandler(console_handler)
logger.addHandler(file_handler)

logger.debug("Этого сообщения не будет в консоли оно запишется в файл")
logger.info("Сервер успешно запущен на порту 8000")
logger.warning("База данных отвечает медленнее обычного")

try:
    result= 1/0
except ZeroDivisionError:
    logger.error("На ноль делить нельзя", exc_info=True)

for i in range(20):
    logger.debug(f"Спам-запись в лог для проверки ротации размера № {i}")
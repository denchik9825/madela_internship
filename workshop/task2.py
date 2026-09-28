import csv
import json.decoder
from typing import TypedDict, Any
from pathlib import Path
import logging

logger = logging.getLogger("stream_logger")
logger.setLevel(logging.DEBUG)
stream_handler = logging.StreamHandler()
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s', datefmt="%Y-%m-%d %H:%M:%S")
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

class User(TypedDict):
    id: int
    name: str
    lastname: str
    email: str
    country: str


class DataValidatorException(Exception):
    pass


class ReadValidCLS:
    """ Класс реализующий чтение и валидацию JSON/CSV файлов,
    для инициализации нужен путь к файлу. Основной метод для чтения это read,
    метод для валидации данных _validate_item, для открытия файлов _read_json,
    _read_csv
    """
    def __init__(self, path:Path) -> None:
        self.path = path
        self._type_file = ["json", "csv"]

    def read(self)->list[User]:
        if not self.path.exists():
            raise FileNotFoundError(f"Неверно указан путь до файла {self.path}")
        file_ext = self.path.suffix.lstrip(".").lower()
        if file_ext not in self._type_file:
            raise ValueError(f"Неподдерживаемый формат файл {file_ext}, доступные {self._type_file}")
        try:
            if file_ext == "json":
                data = self._read_json()
            else:
                data = self._read_csv()
        except (json.decoder.JSONDecodeError, csv.Error) as e:
            raise DataValidatorException(f"Произошла ошибка чтения файла: {e}")
        validate_data:list[User] = []
        for index, row in enumerate(data):
            try:
                valid_item = self._validate_item(row)
                validate_data.append(valid_item)
            except DataValidatorException as e:
                logger.error(f"Произошла ошибка валидации {e}")
        return validate_data

    def _read_json(self)->list[dict[str, Any]]:
        with open(self.path, encoding="utf-8") as f:
            data = json.load(f)
            if not isinstance(data, list):
                raise DataValidatorException(f"JSON должен содержать список объектов")
            return data

    def _read_csv(self)->list[dict[str, Any]]:
        with open(self.path, encoding ="utf-8") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames:
                raise DataValidatorException(f"Файл csv пуст или остутствуют заголовки")
            return list(reader)

    def _validate_item(self, item:dict[str, Any])->User:
        validate_column = {"id", "name", "lastname", "email", "country"}
        column = validate_column - set(item.keys())
        if column:
            raise DataValidatorException(f"В данных отстуствует колонка {column}")
        email = item["email"].strip()
        if "@" not in email:
            raise DataValidatorException(f"Неверно указан email")
        if not item['name']:
            raise DataValidatorException(f"Вы не указали имя")
        if not item['lastname']:
            raise DataValidatorException(f"Вы не указали фамилию")
        if not item['country']:
            raise DataValidatorException(f"Вы не указали страну")
        return User(id=int(item["id"]), name=item["name"], lastname=item["lastname"],email=item["email"], country=item["country"])

if __name__ == "__main__":
    try:
        path = Path(__file__).parent.absolute()
        path_json = path/'practik.json'
        path_1 = Path(r"D:\Стажировка\praktika_1_ned\practick.csv")
        validator = ReadValidCLS(path_json)
        result = validator.read()
        logger.info("Данные были успешно валидированы")
        logger.debug(result)
    except DataValidatorException as e:
        logger.error(f"Произошла ошибка {e}")
    except FileNotFoundError as e:
        logger.error(f"Произошла ошибка {e}")



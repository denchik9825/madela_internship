##Singleton - гарантирует что у класса есть только один экземпляр
class Singleton:
    _isinstance = None
    def __new__(cls, *args, **kwargs):
        if not cls._isinstance:
            cls._isinstance = super(Singleton, cls).__new__(cls)
        return cls._isinstance
s1 = Singleton()
s2 = Singleton()
print(s1 is s2)

## Фабрчиный метод - делегирует создание объектов подклассам или специальным функциям

class Chair:
    def sit_on(self):
        return f"Вы сели на стул"

class Sofa:
    def sit_on(self):
        return f"Вы легли на диваан"

def furniture_factory(typing:str):
    fict = {
        "chair": Chair,
        "sofa": Sofa
    }
    if typing not in fict:
        raise ValueError("Unknown furniture type")
    return fict[typing]()
furniture = furniture_factory("chair")
print(furniture.sit_on())


##Абстрактная фабрика - ПРЕДОСТАВЛЯЕТ ИНТЕРФЕЙС ДЛЯ СОЗДАНИЯ СЕМЕЙСТВ ВЗАИМОСВЯЗАННЫХ ОБЪЕКТОВ НЕ ПРИВЯЗЫВАЯСЬ К КОНКРЕТНЫМ КЛАССАМ

from abc import ABC, abstractmethod

class ModernChair:
    pass
class ModernSofa:
    pass

class VictorianChair:
    pass
class VictorianSofa:
    pass

class FurnitureFactory(ABC):
    @abstractmethod
    def create_chair(self):
        pass
    @abstractmethod
    def create_sofa(self):
        pass

class ModernFurnitureFactory(FurnitureFactory):
    def create_chair(self):
        return ModernChair()
    def create_sofa(self):
        return ModernSofa()

class VictorianFurnitureFactory(FurnitureFactory):
    def create_chair(self):
        return VictorianChair()
    def create_sofa(self):
        return VictorianSofa()


# Клиентский код работает с абстракцией
def setup_room(factory: FurnitureFactory):
    chair = factory.create_chair()
    sofa = factory.create_sofa()
    return chair, sofa

room_chair, room_sofa = setup_room(ModernFurnitureFactory())
print(type(room_chair)) 
## Repository (Репозиторий)Паттерн архитектуры, который изолирует доменную логику от деталей хранения данных (БД, файлы, внешнее API). Код думает, что работает с коллекцией объектов в памяти.
class User:
    def __init__(self, user_id: int, name: str):
        self.id = user_id
        self.name = name

# Интерфейс репозитория
class UserRepository:
    def __init__(self):
        # Имитируем базу данных в памяти
        self._db = {}

    def add(self, user: User):
        self._db[user.id] = user

    def get_by_id(self, user_id: int) -> User:
        return self._db.get(user_id)

# Использование
repo = UserRepository()
repo.add(User(1, "Алексей"))

user = repo.get_by_id(1)
print(user.name)  # Алексей


## Mixin (Примесь)Это форма множественного наследования, где класс-миксин используется исключительно для добавления определенного функционала в другие классы. У миксинов нет своего состояния (атрибутов __init__).python# Миксин для сериализации в JSON
class JsonSerializableMixin:
    def to_json(self):
        import json
        return json.dumps(self.__dict__)

# Основные классы
class Car(JsonSerializableMixin):
    def __init__(self, brand, model):
        self.brand = brand
        self.model = model

class Person(JsonSerializableMixin):
    def __init__(self, name, age):
        self.name = name
        self.age = age

# Использование
p = Person("Иван", 25)
print(p.to_json())  # {"name": "\u0418\u0432\u0430\u043d", "age": 25}

## Generic (Обобщения)Концепция, позволяющая писать код, который может работать с разными типами данных, сохраняя при этом проверку типов (строгую типизацию) с помощью статических анализаторов (например, mypy). В Python реализуется через модуль typing.pythonfrom typing import TypeVar, Generic

# Объявляем переменную типа T
T = TypeVar('T')

# Класс-контейнер, который может хранить любой тип T
class Box(Generic[T]):
    def __init__(self, content: T):
        self._content: T = content

    def get_content(self) -> T:
        return self._content

# Использование (анализаторы типов поймут, что внутри)
int_box = Box[int](123)
str_box = Box[str]("Привет")

print(int_box.get_content() + 5)     # Работает
# print(str_box.get_content() + 5) 
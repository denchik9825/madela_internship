from pydantic import BaseModel, Field, EmailStr, field_validator, computed_field, ConfigDict
from datetime import date
class PydanticModel(BaseModel):
    name: str
    age: int = Field(ge=0)
    lastname:str =  Field(..., alias="lastname")


print(PydanticModel(name= "Денис", age= 4,lastname= "Грачев"))

class User(BaseModel):
    name: str
    age: int = Field(ge=0)
    email: EmailStr

print(User(name="Денис", age= 4,email="grach@mail.ru"))

class User1(BaseModel):
    age: int

    @field_validator("age")
    def age_validator(cls, v):
        if v <=18:
            raise ValueError("Возраст должен быть больше 18лет")
        return v
print(User1(age=19))

class User2(BaseModel):
    name: str
    surname: str

    @computed_field(return_type= str)
    def fullname(self):
        return f"{self.name} {self.surname}"

print(User2(name="Денис", surname="Грачев"))
print(User2(name="Денис", surname="Грачев").model_dump_json())
print(User2(name="Денис", surname="Грачев").model_dump())

class User(BaseModel):
    id: int
    name: str = 'John Doe'
    birthday_date: date

    # Без этой строчки model_validate(orm_instance) упадет с ошибкой!
    model_config = ConfigDict(from_attributes=True)

class UserORM:
    def __init__(self):
        self.id = 15
        self.birthday_date = date(1995, 5, 20)
        # Поля name у объекта нет вообще!

db_user = UserORM()

# Благодаря model_config мы можем использовать метод model_validate!
# Pydantic сам прочитает свойства через точку и подставит дефолтное имя:
validated_user = User.model_validate(db_user)

print(validated_user.id)            # Выведет: 15
print(validated_user.name)          # Выведет: John Doe (сработало дефолтное значение!)
print(validated_user.birthday_date)

#Декораторы @model_validator, @field_validator и @computed_field позволяют гибко и эффективно управлять валидацией данных в моделях Pydantic,
#а также добавлять вычисляемые поля. Валидация на уровне модели полезна для комплексных проверок,
#в то время как вычисляемые поля облегчают работу с производными значениями, не требуя дополнительной логики в коде.
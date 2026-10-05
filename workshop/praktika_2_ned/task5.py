from pydantic import BaseModel, Field, EmailStr, ConfigDict


class User(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str = Field(max_length=50, min_length=2)
    last_name: str = Field(max_length=50, min_length=2)
    age: int = Field(ge=0, le=100)
    email: EmailStr

class FakeUserFromDB:
    def __init__(self, name, last_name, age, email):
        self.name = name
        self.last_name = last_name
        self.age = age
        self.email = email

def exapmple():
    """Имитация запроса в БД для поучения пользователя"""
    mock_response_bd = FakeUserFromDB(name="Ivan", last_name="Ivanov", age=20, email="ivanov@mail.ru")
    res = User.model_validate(mock_response_bd)

    return res.model_dump_json()

if __name__ == "__main__":
    res = exapmple()
    print(res)
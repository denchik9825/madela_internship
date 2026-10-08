#Дескриптор — это объектовый атрибут с поведением, определяемым методами в его классе.
# Если просто — это способ, с помощью которого объект может контролировать доступ
# к его атрибутам, используя специально определенные методы __get__, __set__, и __delete__.

class Descriptor:
    def __get__(self, instance, owner):
        return "значение"

class MyClass:
    attr = Descriptor()
myobj = MyClass()
print(myobj.attr)

class Descriptor1:
    def __set__(self, instance, value):
        print(f"Установка знaчения, {value}")
        self.__value = value

class MyClass1:
    attr = Descriptor1()

myobj1 = MyClass1()
myobj1.attr = 5

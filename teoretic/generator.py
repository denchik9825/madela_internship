def simple_generator():
    yield 1
    yield 2
    yield 3


gen = simple_generator()
print(next(gen))  # 1
print(next(gen))  # 2
print(next(gen))  # 3

#Генераторные выражения
gen = (x ** 2 for x in range(10))

print(next(gen))  # 0
print(next(gen))  # 1
print(next(gen))  # 4


def read_large_file(filename):
    with open(filename, "r", encoding="utf-8") as file:
        for line in file:
            yield line.strip()  # Убираем лишние пробелы


# Использование:
for line in read_large_file("huge_data.txt"):
    print(line)  # Читаем строки по одной
from collections import defaultdict, Counter, deque, namedtuple,OrderedDict

named = namedtuple('User',["name", "surname", "age", "position"])

user = named(name = "Иван", surname="Иванов", age="25", position="Python-разработчик")
print(user.name)
print(user.surname)
print(user.age)
print(user.position)
from collections import defaultdict
data = [('Russia', 'Moscow'), ('Russia', 'Spb'), ('France', 'Paris')]
groups = defaultdict(list)
for country, city in data:
    groups[country].append(city)

from collections import Counter

text = "apple banana apple orange banana apple"
words = text.split()

counts = Counter(words)
print(counts)  # Counter({'apple': 3, 'banana': 2, 'orange': 1})

# Самые популярные элементы (Топ-2)
print(counts.most_common(2))  # [('apple', 3), ('banana', 2)]



import heapq

# Создаем пустой список (наша будущая куча)
tasks = []

# Добавляем задачи в виде кортежей: (приоритет, название)
# Чем меньше число приоритета, тем важнее задача
heapq.heappush(tasks, (3, "Написать тесты"))
heapq.heappush(tasks, (1, "Исправить критический баг на прод"))
heapq.heappush(tasks, (2, "Созвон с командой"))

# Посмотрим на элемент с индексом 0 — там ВСЕГДА самый приоритетный (минимальный) элемент
print("Самая важная задача:", tasks[0])
# Выведет: (1, 'Исправить критический баг на прод')

# Извлекаем задачи по очереди их приоритета (метод heappop)
while tasks:
    priority, task_name = heapq.heappop(tasks)
    print(f"Выполняется: {task_name} (Приоритет: {priority})")


import bisect

# Границы оценок: 0-59 (F), 60-69 (D), 70-79 (C), 80-89 (B), 90-100 (A)
breakpoints = [60, 70, 80, 90]
grades = ['F', 'D', 'C', 'B', 'A']

def get_grade(score):
    # Находим индекс диапазона с помощью бинарного поиска
    idx = bisect.bisect_right(breakpoints, score)
    return grades[idx]

print(get_grade(55))  # F
print(get_grade(85))  # B
print(get_grade(95))  # A
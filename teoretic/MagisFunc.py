class Point:
    def __init__(self, x: int, y: int):
        self._x = x
        self._y = y

    # Переопределили равенство
    def __eq__(self, other):
        if not isinstance(other, Point):
            return NotImplemented
        return self._x == other._x and self._y == other._y

    # Восстанавливаем хешируемость
    def __hash__(self):
        # Хешируем кортеж неизменяемых атрибутов
        return hash((self._x, self._y))

p1 = Point(1, 2)
p2 = Point(1, 2)

# Благодаря __eq__ они равны
print(p1 == p2) # True
print(hash(p1))
# Благодаря __hash__ мы можем положить их в множество
unique_points = {p1, p2}
print(len(unique_points)) # Вывод: 1 (дубликат p2 отсеялся)
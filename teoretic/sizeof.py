import sys

a = [3,4]
print(sys.getsizeof(a))


import weakref

def on_object_finalize(weak_ref):
    print("Объект был удалён:", weak_ref)

class CachedData:
    __slots__ = ('data', '__weakref__')

    def __init__(self, data):
        self.data = data

data_obj = CachedData("Важные данные")
weak_data = weakref.ref(data_obj, on_object_finalize)
print("Слабая ссылка:", weak_data())
del data_obj



import gc

# 1. Проверить, включен ли сборщик мусора
print(gc.isenabled())  # True

# 2. Отключить автоматическую сборку (полезно для критичных к скорости участков кода)
gc.disable()

# 3. Запустить сборку мусора вручную (принудительно найти и удалить циклические ссылки)
unreachable_objects = gc.collect()
print(f"Удалено объектов с циклическими ссылками: {unreachable_objects}")

# 4. Включить обратно
gc.enable()

# Основные функции модуля gc для управления сборкой мусора:
#
# gc.enable() — включает автоматическую сборку мусора
# gc.disable() — отключает автоматическую сборку мусора
# gc.isenabled() — проверяет, включена ли автоматическая сборка
# gc.collect([generation]) — запускает сборку мусора для указанного поколения (или для всех поколений, если параметр не указан)
# gc.get_threshold() — возвращает текущие пороговые значения для поколений
# gc.set_threshold(threshold0[, threshold1[, threshold2]]) — устанавливает новые пороговые значения
# Рассмотрим пример использова
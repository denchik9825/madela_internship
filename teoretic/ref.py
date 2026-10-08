import weakref

class Resource:
    def __init__(self, name):
        self.name = name

    def __repr__(self):
        return f"<Resource {self.name}>"

res = Resource("CacheResource")
weak_res = weakref.ref(res)
print("До удаления:", weak_res)
del res
print("После удаления:", weak_res())
# До удаления: <Resource CacheResource>
# После удаления: None


import weakref


class Image:

    def __init__(self, name):
        self.name = name


# Наш кэш. Он НЕ удерживает объекты в памяти "насильно"
image_cache = weakref.WeakValueDictionary()

# Создаем картинку (1 сильная ссылка из переменной avatar)
avatar = Image("avatar.png")
image_cache["user_1"] = avatar  # Кладем в кэш

print(
    list(image_cache.keys())
)  # ['user_1'] — картинка в кэше, пока жива переменная avatar

del avatar  # Пользователь ушел, мы удалили сильную ссылку

# Кэш автоматически стал пустым! Память освободилась сама.
print(list(image_cache.keys()))  # []
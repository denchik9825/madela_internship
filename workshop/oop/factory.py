from abc import ABC, abstractmethod

# ---------- Abstract Products ----------
class Shirt(ABC):
    @abstractmethod
    def describe(self):
        pass

class Shoes(ABC):
    @abstractmethod
    def describe(self):
        pass

# ---------- Concrete Products: Casual ----------
class CasualShirt(Shirt):
    def describe(self):
        return "Casual Shirt 👕"

class CasualShoes(Shoes):
    def describe(self):
        return "Casual Shoes 👟"

# ---------- Concrete Products: Formal ----------
class FormalShirt(Shirt):
    def describe(self):
        return "Formal Shirt 👔"

class FormalShoes(Shoes):
    def describe(self):
        return "Formal Shoes 👞"

# ---------- Abstract Factory ----------
class ShopFactory(ABC):
    @abstractmethod
    def create_shirt(self) -> Shirt:
        pass

    @abstractmethod
    def create_shoes(self) -> Shoes:
        pass

# ---------- Concrete Factories ----------
class CasualShop(ShopFactory):
    def create_shirt(self) -> Shirt:
        return CasualShirt()

    def create_shoes(self) -> Shoes:
        return CasualShoes()

class FormalShop(ShopFactory):
    def create_shirt(self) -> Shirt:
        return FormalShirt()

    def create_shoes(self) -> Shoes:
        return FormalShoes()

# ---------- Client Code ----------
def buy_outfit(factory: ShopFactory):
    shirt = factory.create_shirt()
    shoes = factory.create_shoes()
    print(shirt.describe())
    print(shoes.describe())

# ---------- Usage ----------

if __name__ == "__main__":

	print("Casual Shop:")
	buy_outfit(CasualShop())

	print("\nFormal Shop:")
	buy_outfit(FormalShop())

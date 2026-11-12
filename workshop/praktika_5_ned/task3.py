def create_order(order_id):
    print(f"заказ {order_id}: создан")


def pay(order_id, fail):
    if fail:
        raise RuntimeError("оплата не прошла")
    print(f"заказ {order_id}: оплачен")


def deliver(order_id, fail):
    if fail:
        raise RuntimeError("доставка не удалась")
    print(f"заказ {order_id}: доставлен")


def cancel_order(order_id):
    print(f"заказ {order_id}: отменён")


def refund(order_id):
    print(f"заказ {order_id}: деньги возвращены")


def run_saga(order_id, fail_payment=False, fail_delivery=False):
    compensations = []

    try:
        create_order(order_id)
        compensations.append(cancel_order)

        pay(order_id, fail_payment)
        compensations.append(refund)

        deliver(order_id, fail_delivery)
    except Exception as error:
        print("ошибка:", error)
        for compensate in reversed(compensations):
            compensate(order_id)
        print(f"заказ {order_id}: сага завершена с компенсацией")
    else:
        print(f"заказ {order_id}: сага завершена успешно")


def main():
    print("Успешный заказ:")
    run_saga(1)
    print()

    print("Оплата не прошла:")
    run_saga(2, fail_payment=True)
    print()

    print("Доставка не удалась:")
    run_saga(3, fail_delivery=True)


if __name__ == "__main__":
    main()

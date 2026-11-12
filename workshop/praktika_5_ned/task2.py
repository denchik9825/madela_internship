import celery

app = celery.Celery(
    "task2",
    broker="amqp://guest:guest@localhost:5672//",
    backend="rpc://",
)


@app.task(bind=True, max_retries=3)
def process_order(self, order_id, fail_times=2):
    attempt = self.request.retries + 1
    print(f"попытка {attempt} для заказа {order_id}")

    if attempt <= fail_times:
        raise self.retry(countdown=2, exc=RuntimeError("временная ошибка"))

    return f"заказ {order_id} обработан с попытки {attempt}"


def main():
    result = process_order.delay(42, fail_times=2)
    print("Задача отправлена, id:", result.id)

    try:
        print("Результат:", result.get(timeout=60))
    except Exception as error:
        print("Не дождались результата:", type(error).__name__)
        print("Проверь, что воркер запущен: celery -A task2 worker -l info")


if __name__ == "__main__":
    main()

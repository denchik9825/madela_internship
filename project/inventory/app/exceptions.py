class BusinessError(Exception):
    """Базовый класс для ожидаемых бизнес-конфликтов.

    Такие ошибки:
    - означают, что операция не может быть выполнена при текущем состоянии данных;
    - повторная попытка не поможет (состояние не изменится само);
    - должны приводить к публикации *_failed события и НЕ должны retry'иться бесконечно.
    """
    def __init__(self, message: str, *, order_id: int | None = None):
        self.order_id = order_id
        super().__init__(message)


class CannotCancel(BusinessError):
    """Резервацию нельзя отменить в текущем состоянии."""

    def __init__(self, order_id: int, reason: str):
        self.reason = reason
        super().__init__(f"cannot cancel reservation for order {order_id}: {reason}", order_id=order_id)

class CannotConfirm(BusinessError):
    """Резервацию нельзя подтвердить в текущем состоянии."""

    def __init__(self, order_id: int, reason: str):
        self.reason = reason
        super().__init__(f"cannot confirm reservation for order {order_id}: {reason}", order_id=order_id)

class InsufficientStock(BusinessError):
    def __init__(self, order_id: int, product_id: int, requested: int, available: int):
        self.product_id = product_id
        self.requested = requested
        self.available = available
        super().__init__(
            f"insufficient stock for product {product_id}: "
            f"requested {requested}, available {available}",
            order_id=order_id,
        )

class ProductNotFound(BusinessError):
    def __init__(self, product_id: int):
        self.product_id = product_id
        super().__init__(f"product {product_id} not found")
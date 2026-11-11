class PermanentTelegramError(Exception):
    """Повторять бесполезно: бот заблокирован, чат не найден и т.п."""


class TransientTelegramError(Exception):
    """Временная ошибка: сеть, 429, 5xx. Сообщение нужно повторить."""
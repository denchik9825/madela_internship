from aio_pika.abc import AbstractChannel, AbstractExchange, AbstractRobustConnection

broker_ready: bool = False
broker_conn: AbstractRobustConnection | None = None
broker_channel: AbstractChannel | None = None
broker_exchange: AbstractExchange | None = None

import asyncio
import json

import redis.asyncio as redis

HOST = "localhost"
PORT = 6380
CHANNEL = "events"


async def subscriber(name, count, ready):
    client = redis.Redis(host=HOST, port=PORT)
    pubsub = client.pubsub()
    await pubsub.subscribe(CHANNEL)
    print(f"{name}: подписался на {CHANNEL}")
    ready.set()

    received = 0
    async for message in pubsub.listen():
        if message["type"] != "message":
            continue
        event = json.loads(message["data"])
        print(f"{name}: получил {event['type']} #{event['id']}")
        received += 1
        if received == count:
            break

    await pubsub.unsubscribe(CHANNEL)
    await client.aclose()


async def publisher():
    client = redis.Redis(host=HOST, port=PORT)
    events = [
        {"type": "order.created", "id": 1},
        {"type": "payment.done", "id": 1},
    ]

    for event in events:
        await client.publish(CHANNEL, json.dumps(event))
        print("отправлено:", event["type"])

    await client.aclose()


async def main():
    email_ready = asyncio.Event()
    analytics_ready = asyncio.Event()

    tasks = [
        asyncio.create_task(subscriber("email", 2, email_ready)),
        asyncio.create_task(subscriber("analytics", 2, analytics_ready)),
    ]

    await email_ready.wait()
    await analytics_ready.wait()

    await publisher()
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())

import asyncio

import httpx


async def get_with_retry(client, url, timeout=2, retries=3, delay=1):
    for attempt in range(1, retries + 1):
        try:
            response = await client.get(url, timeout=timeout)
            if response.status_code == 200:
                print(f"попытка {attempt}: статус {response.status_code}")
                return response
            print(f"попытка {attempt}: статус {response.status_code}, не получилось")
        except Exception as error:
            print(f"попытка {attempt}: ошибка {type(error).__name__}")

        if attempt < retries:
            await asyncio.sleep(delay)

    print("все попытки закончились неудачно")
    return None


async def main():
    async with httpx.AsyncClient() as client:
        print("Обычный запрос:")
        await get_with_retry(client, "https://example.com", timeout=5, retries=1)

        print()
        print("Сервер отвечает ошибкой 500:")
        await get_with_retry(client, "https://httpbin.org/status/500", timeout=5, retries=3)

        print()
        print("Сервер отвечает слишком долго:")
        await get_with_retry(client, "https://httpbin.org/delay/2", timeout=1, retries=2)


if __name__ == "__main__":
    asyncio.run(main())

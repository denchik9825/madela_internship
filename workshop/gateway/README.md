# Simple FastAPI API Gateway + Orders Mock

Minimal demo: FastAPI gateway proxies to a mock orders service, with plain HTML front.

```
gateway/          -> FastAPI gateway on :8000, serves HTML + proxies /api/orders/*
  main.py
  static/index.html
orders/           -> FastAPI mock service on :8001
  main.py
docker-compose.yml
```

## Run (docker)

```bash
docker compose up --build
```

Open:
- Front: http://localhost:8000
- Gateway health: http://localhost:8000/health
- Gateway API: http://localhost:8000/api/orders
- Orders direct: http://localhost:8001/orders
- Gateway docs: http://localhost:8000/docs
- Orders docs: http://localhost:8001/docs
```

## Run (local, no docker)

```bash
# terminal 1
pip install -r orders/requirements.txt
uvicorn main:app --port 8001 --app-dir orders

# terminal 2
pip install -r gateway/requirements.txt
ORDERS_URL=http://localhost:8001 uvicorn main:app --port 8000 --app-dir gateway
```

Then open http://localhost:8000

## API

| Method | Gateway | Proxied to |
|--------|---------|------------|
| GET    | `/api/orders` | `GET /orders` |
| GET    | `/api/orders/{id}` | `GET /orders/{id}` |
| POST   | `/api/orders` `{"customer","item","qty"}` | `POST /orders` |

Example:

```bash
curl localhost:8000/api/orders
curl -X POST localhost:8000/api/orders -H 'Content-Type: application/json' -d '{"customer":"dave","item":"book","qty":1}'
```

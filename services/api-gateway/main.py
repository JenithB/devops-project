from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import httpx, time
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response

app = FastAPI(title="NexusShop API Gateway")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
REQUEST_COUNT = Counter('gateway_requests_total','Total',['service','status'])
REQUEST_LATENCY = Histogram('gateway_request_latency_seconds','Latency',['service'])

SERVICES = {
    "users":    "http://user-service:8000",
    "products": "http://product-service:8000",
    "orders":   "http://order-service:8000",
    "payments": "http://payment-service:8000",
}

async def proxy(service_name, path, method, body=None, params=None):
    base = SERVICES.get(service_name)
    if not base: raise HTTPException(404, f"Service '{service_name}' not found")
    start = time.time()
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.request(method, f"{base}{path}", json=body, params=params)
        REQUEST_COUNT.labels(service_name, resp.status_code).inc()
        REQUEST_LATENCY.labels(service_name).observe(time.time()-start)
        return JSONResponse(content=resp.json(), status_code=resp.status_code)
    except httpx.ConnectError:
        raise HTTPException(503, f"Service '{service_name}' unavailable")

@app.get("/health")
async def health():
    results = {}
    async with httpx.AsyncClient(timeout=3.0) as client:
        for name, url in SERVICES.items():
            try: results[name] = (await client.get(f"{url}/health")).json()
            except: results[name] = {"status":"unreachable"}
    return {"gateway":"healthy","services":results}

@app.get("/metrics")
def metrics(): return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/api/stats")
async def all_stats():
    stats = {}
    async with httpx.AsyncClient(timeout=5.0) as client:
        for name, url in SERVICES.items():
            try: stats[name] = (await client.get(f"{url}/stats")).json()
            except: stats[name] = {"error":"unavailable"}
    return stats

@app.get("/api/users")
async def get_users(): return await proxy("users","/users","GET")

@app.get("/api/users/{user_id}")
async def get_user(user_id: str): return await proxy("users",f"/users/{user_id}","GET")

@app.post("/api/users")
async def create_user(request: Request): return await proxy("users","/users","POST",body=await request.json())

@app.get("/api/products")
async def get_products(category: str=None): return await proxy("products","/products","GET",params={"category":category} if category else None)

@app.get("/api/products/{product_id}")
async def get_product(product_id: str): return await proxy("products",f"/products/{product_id}","GET")

@app.post("/api/products")
async def create_product(request: Request): return await proxy("products","/products","POST",body=await request.json())

@app.get("/api/orders")
async def get_orders(user_id: str=None): return await proxy("orders","/orders","GET",params={"user_id":user_id} if user_id else None)

@app.get("/api/orders/{order_id}")
async def get_order(order_id: str): return await proxy("orders",f"/orders/{order_id}","GET")

@app.post("/api/orders")
async def create_order(request: Request): return await proxy("orders","/orders","POST",body=await request.json())

@app.put("/api/orders/{order_id}/status")
async def update_order_status(order_id: str, status: str): return await proxy("orders",f"/orders/{order_id}/status","PUT",params={"status":status})

@app.get("/api/payments")
async def get_payments(): return await proxy("payments","/payments","GET")

@app.post("/api/payments/process")
async def process_payment(request: Request): return await proxy("payments","/payments/process","POST",body=await request.json())
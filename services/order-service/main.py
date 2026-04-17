from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import uuid, time, httpx
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response

app = FastAPI(title="Order Service")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
REQUEST_COUNT = Counter('order_service_requests_total','Total',['method','endpoint','status'])
REQUEST_LATENCY = Histogram('order_service_request_latency_seconds','Latency')
PRODUCT_SERVICE_URL = "http://product-service:8000"

orders_db = {
    "o1":{"id":"o1","user_id":"u1","items":[{"product_id":"p1","qty":1,"price":1299.99}],"total":1299.99,"status":"delivered","created_at":"2024-03-01"},
    "o2":{"id":"o2","user_id":"u2","items":[{"product_id":"p2","qty":2,"price":199.99}],"total":399.98,"status":"shipped","created_at":"2024-03-10"},
    "o3":{"id":"o3","user_id":"u3","items":[{"product_id":"p3","qty":1,"price":249.99}],"total":249.99,"status":"processing","created_at":"2024-03-15"},
}

class OrderItem(BaseModel):
    product_id: str; qty: int; price: float

class Order(BaseModel):
    user_id: str; items: List[OrderItem]

@app.get("/health")
def health(): return {"status":"healthy","service":"order-service"}

@app.get("/metrics")
def metrics(): return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/orders")
def get_orders(user_id: Optional[str]=None):
    result = list(orders_db.values())
    if user_id: result = [o for o in result if o["user_id"]==user_id]
    return {"orders":result,"total":len(result)}

@app.get("/orders/{order_id}")
def get_order(order_id: str):
    if order_id not in orders_db: raise HTTPException(404,"Not found")
    return orders_db[order_id]

@app.post("/orders")
async def create_order(order: Order):
    oid = "o"+str(uuid.uuid4())[:8]
    total = sum(i.price*i.qty for i in order.items)
    async with httpx.AsyncClient() as client:
        for item in order.items:
            try: await client.put(f"{PRODUCT_SERVICE_URL}/products/{item.product_id}/stock",params={"quantity":item.qty},timeout=3.0)
            except: pass
    new_order = {"id":oid,"user_id":order.user_id,"items":[i.dict() for i in order.items],"total":round(total,2),"status":"processing","created_at":time.strftime("%Y-%m-%d")}
    orders_db[oid] = new_order
    REQUEST_COUNT.labels("POST","/orders","201").inc()
    return new_order

@app.put("/orders/{order_id}/status")
def update_status(order_id: str, status: str):
    if order_id not in orders_db: raise HTTPException(404,"Not found")
    orders_db[order_id]["status"] = status
    return orders_db[order_id]

@app.get("/stats")
def stats():
    statuses = {}
    revenue = 0
    for o in orders_db.values():
        statuses[o["status"]] = statuses.get(o["status"],0)+1
        revenue += o["total"]
    return {"total_orders":len(orders_db),"status_breakdown":statuses,"total_revenue":round(revenue,2),"service":"order-service"}
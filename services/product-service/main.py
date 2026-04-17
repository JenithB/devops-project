from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import uuid, time
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response

app = FastAPI(title="Product Service")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
REQUEST_COUNT = Counter('product_service_requests_total','Total',['method','endpoint','status'])
REQUEST_LATENCY = Histogram('product_service_request_latency_seconds','Latency')

products_db = {
    "p1":{"id":"p1","name":"Quantum Laptop Pro","category":"Electronics","price":1299.99,"stock":45,"description":"Next-gen laptop with AI cores","rating":4.8},
    "p2":{"id":"p2","name":"Nebula Wireless Earbuds","category":"Electronics","price":199.99,"stock":120,"description":"360 spatial audio earbuds","rating":4.6},
    "p3":{"id":"p3","name":"HyperDrive SSD 2TB","category":"Storage","price":249.99,"stock":80,"description":"7000MB/s NVMe SSD","rating":4.9},
    "p4":{"id":"p4","name":"Ergon Pro Chair","category":"Furniture","price":599.99,"stock":30,"description":"Lumbar-support ergonomic chair","rating":4.7},
    "p5":{"id":"p5","name":"UltraWide 4K Monitor","category":"Electronics","price":899.99,"stock":25,"description":"34-inch curved 4K display","rating":4.8},
    "p6":{"id":"p6","name":"MechKey Tenkeyless","category":"Peripherals","price":149.99,"stock":60,"description":"Mechanical keyboard, tactile switches","rating":4.5},
}

class Product(BaseModel):
    name: str; category: str; price: float; stock: int; description: str; rating: Optional[float]=4.0

@app.get("/health")
def health(): return {"status":"healthy","service":"product-service"}

@app.get("/metrics")
def metrics(): return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/products")
def get_products(category: Optional[str]=None):
    result = list(products_db.values())
    if category: result = [p for p in result if p["category"].lower()==category.lower()]
    REQUEST_COUNT.labels("GET","/products","200").inc()
    return {"products":result,"total":len(result)}

@app.get("/products/{product_id}")
def get_product(product_id: str):
    if product_id not in products_db: raise HTTPException(404,"Not found")
    return products_db[product_id]

@app.post("/products")
def create_product(product: Product):
    pid = "p"+str(uuid.uuid4())[:8]
    products_db[pid] = {"id":pid,**product.dict()}
    return products_db[pid]

@app.put("/products/{product_id}/stock")
def update_stock(product_id: str, quantity: int):
    if product_id not in products_db: raise HTTPException(404,"Not found")
    products_db[product_id]["stock"] -= quantity
    return {"product_id":product_id,"new_stock":products_db[product_id]["stock"]}

@app.get("/stats")
def stats():
    total_value = sum(p["price"]*p["stock"] for p in products_db.values())
    return {"total_products":len(products_db),"categories":list(set(p["category"] for p in products_db.values())),"total_inventory_value":round(total_value,2),"service":"product-service"}
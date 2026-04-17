from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import uuid, time, logging, json
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("user-service")
app = FastAPI(title="User Service")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

REQUEST_COUNT = Counter('user_service_requests_total', 'Total requests', ['method', 'endpoint', 'status'])
REQUEST_LATENCY = Histogram('user_service_request_latency_seconds', 'Latency')

users_db = {
    "u1": {"id":"u1","name":"Alice Johnson","email":"alice@nexusshop.com","role":"admin","created_at":"2024-01-01"},
    "u2": {"id":"u2","name":"Bob Smith","email":"bob@nexusshop.com","role":"customer","created_at":"2024-01-15"},
    "u3": {"id":"u3","name":"Carol White","email":"carol@nexusshop.com","role":"customer","created_at":"2024-02-01"},
}

class User(BaseModel):
    name: str
    email: str
    role: Optional[str] = "customer"

@app.get("/health")
def health(): return {"status":"healthy","service":"user-service"}

@app.get("/metrics")
def metrics(): return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/users")
def get_users():
    REQUEST_COUNT.labels("GET","/users","200").inc()
    return {"users": list(users_db.values()), "total": len(users_db)}

@app.get("/users/{user_id}")
def get_user(user_id: str):
    if user_id not in users_db: raise HTTPException(404, "User not found")
    return users_db[user_id]

@app.post("/users")
def create_user(user: User):
    uid = "u" + str(uuid.uuid4())[:8]
    users_db[uid] = {"id":uid,**user.dict(),"created_at":time.strftime("%Y-%m-%d")}
    REQUEST_COUNT.labels("POST","/users","201").inc()
    return users_db[uid]

@app.get("/stats")
def stats():
    return {"total_users":len(users_db),"admins":sum(1 for u in users_db.values() if u["role"]=="admin"),"customers":sum(1 for u in users_db.values() if u["role"]=="customer"),"service":"user-service"}
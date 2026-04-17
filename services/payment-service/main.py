from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import uuid, time
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response

app = FastAPI(title="Payment Service")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
REQUEST_COUNT = Counter('payment_service_requests_total','Total',['method','endpoint','status'])
REQUEST_LATENCY = Histogram('payment_service_request_latency_seconds','Latency')

payments_db = {
    "pay1":{"id":"pay1","order_id":"o1","amount":1299.99,"method":"credit_card","status":"success","card_last4":"4242","created_at":"2024-03-01"},
    "pay2":{"id":"pay2","order_id":"o2","amount":399.98,"method":"debit_card","status":"success","card_last4":"1234","created_at":"2024-03-10"},
    "pay3":{"id":"pay3","order_id":"o3","amount":249.99,"method":"upi","status":"pending","card_last4":"N/A","created_at":"2024-03-15"},
}

class PaymentRequest(BaseModel):
    order_id: str; amount: float; method: str
    card_number: Optional[str]="4111111111111111"
    card_holder: Optional[str]="Demo User"
    expiry: Optional[str]="12/26"
    cvv: Optional[str]="123"

@app.get("/health")
def health(): return {"status":"healthy","service":"payment-service"}

@app.get("/metrics")
def metrics(): return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/payments")
def get_payments(): return {"payments":list(payments_db.values()),"total":len(payments_db)}

@app.get("/payments/{payment_id}")
def get_payment(payment_id: str):
    if payment_id not in payments_db: raise HTTPException(404,"Not found")
    return payments_db[payment_id]

@app.post("/payments/process")
def process_payment(req: PaymentRequest):
    pid = "pay"+str(uuid.uuid4())[:8]
    card_last4 = req.card_number[-4:] if req.card_number and len(req.card_number)>=4 else "0000"
    payment = {"id":pid,"order_id":req.order_id,"amount":req.amount,"method":req.method,"status":"success","card_last4":card_last4,"transaction_ref":"TXN"+str(uuid.uuid4())[:12].upper(),"created_at":time.strftime("%Y-%m-%d %H:%M:%S")}
    payments_db[pid] = payment
    REQUEST_COUNT.labels("POST","/payments/process","201").inc()
    return payment

@app.get("/stats")
def stats():
    total = sum(p["amount"] for p in payments_db.values() if p["status"]=="success")
    return {"total_payments":len(payments_db),"successful":sum(1 for p in payments_db.values() if p["status"]=="success"),"pending":sum(1 for p in payments_db.values() if p["status"]=="pending"),"total_processed":round(total,2),"service":"payment-service"}
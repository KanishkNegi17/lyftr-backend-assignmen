import hmac
import hashlib
import json
import time
import logging
from datetime import datetime
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
import uuid
from typing import Optional
from fastapi import FastAPI, Header, Request, HTTPException, Depends, Response, Query
from sqlalchemy import text, func, desc, distinct
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.storage import init_db, get_db
from app.models import Message
from app.config import settings, WebhookPayload
from app.logging_utils import log_json
from app.metrics import HTTP_REQUESTS_TOTAL, WEBHOOK_REQUESTS_TOTAL, REQUEST_LATENCY

logging.getLogger("uvicorn.access").disabled = True

app = FastAPI()

@app.on_event("startup")
def on_startup():
    init_db()

# --- MIDDLEWARE (The Logger) ---
@app.middleware("http")
async def log_requests(request: Request, call_next):
    # 1. Generate Request ID & Start Timer
    request_id = str(uuid.uuid4())
    start_time = time.time()
    
    request.state.webhook_context = {}

    # 2. Process the request
    try:
        response = await call_next(request)
        status_code = response.status_code
    except Exception as e:
        # If the app crashes, we still want to log it
        status_code = 500
        raise e
    finally:
        # 3. Calculate Latency
        latency_ms = (time.time() - start_time) * 1000

        # --- METRICS UPDATE ---
        # A. Record Latency
        REQUEST_LATENCY.observe(latency_ms)

        # B. Increment Request Counter
        path = request.url.path
        HTTP_REQUESTS_TOTAL.labels(path=path, status=str(status_code)).inc()
        
        # 4. Gather specific webhook context (if set in the route)
        # We look for these variables attached to the request state
        webhook_context = getattr(request.state, "webhook_context", {})

        # C. Increment Webhook Counter (if applicable)
        if path == "/webhook" and "result" in webhook_context:
            WEBHOOK_REQUESTS_TOTAL.labels(result=webhook_context["result"]).inc()
        
        # 5. Build the Log Object
        log_entry = {
            "ts": datetime.utcnow().isoformat() + "Z",
            "level": "INFO" if status_code < 400 else "ERROR",
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status": status_code,
            "latency_ms": round(latency_ms, 2)
        }
        
        # Merge webhook specific fields (message_id, result, dup) if they exist
        log_entry.update(webhook_context)
        
        # 6. Print JSON
        print(json.dumps(log_entry), flush=True)
        log_json(log_entry)

    return response

# --- Health Checks ---
@app.get("/health/live")
def health_live():
    return {"status": "alive"}

@app.get("/health/ready")
def health_ready(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception:
        raise HTTPException(status_code=503, detail="Database not ready")

# --- METRICS ENDPOINT ---
@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/webhook")
async def receive_webhook(
    request: Request,
    response: Response,
    x_signature: str = Header(None, alias="X-Signature"),
    db: Session = Depends(get_db)
):
    # Initialize log context
    request.state.webhook_context = {}

    body_bytes = await request.body()
    
    if not x_signature:
        request.state.webhook_context["result"] = "missing_signature"
        raise HTTPException(status_code=401, detail="invalid signature")

    computed_sig = hmac.new(
        key=settings.WEBHOOK_SECRET.encode(),
        msg=body_bytes,
        digestmod=hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(computed_sig, x_signature):
        request.state.webhook_context["result"] = "invalid_signature"
        print(f"Auth Failed: Expected {computed_sig}, got {x_signature}")
        raise HTTPException(status_code=401, detail="invalid signature")

    try:
        payload_dict = json.loads(body_bytes)
        data = WebhookPayload(**payload_dict)
        # Add message_id to logs [cite: 167]
        request.state.webhook_context["message_id"] = data.message_id
    except Exception as e:
        request.state.webhook_context["result"] = "validation_error"
        raise HTTPException(status_code=422, detail=str(e))

    try:
        # Create the message object
        new_message = Message(
            message_id=data.message_id,
            from_msisdn=data.from_msisdn,
            to_msisdn=data.to_msisdn,
            ts=data.ts,
            text=data.text
        )
        
        # Try to save it
        db.add(new_message)
        db.commit()
        
        # If we got here, it was successful
        request.state.webhook_context["dup"] = False
        request.state.webhook_context["result"] = "created"
        return {"status": "ok"}

    except IntegrityError:
        # DB blocked us because ID already exists -> Duplicate!
        db.rollback()  # Reset the DB session
        
        request.state.webhook_context["dup"] = True
        request.state.webhook_context["result"] = "duplicate"
        
        # Return 200 OK as required by the test
        return {"status": "ok"}

# --- GET /messages (Read) ---
@app.get("/messages")
def list_messages(
    limit: int = Query(50, gt=0, le=100),
    offset: int = Query(0, ge=0),
    # LISTEN FOR BOTH:
    sender: Optional[str] = None,              # Matches the Test Script
    from_param: Optional[str] = Query(None, alias="from"), # Matches your old code
    receiver: Optional[str] = None,
    since: Optional[str] = None,
    q: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Message)

    # COMBINE LOGIC: Use whichever one is present
    actual_sender = sender or from_param

    if actual_sender and actual_sender.startswith(" "):
        actual_sender = actual_sender.replace(" ","+",1)

    if actual_sender:
        query = query.filter(Message.from_msisdn == actual_sender)
    
    if receiver:
        query = query.filter(Message.to_msisdn == receiver)
    
    if since:
        query = query.filter(Message.ts >= since)
        
    if q:
        query = query.filter(Message.text.contains(q))

    total_count = query.count()
    query = query.order_by(Message.ts.asc(), Message.message_id.asc())
    messages = query.offset(offset).limit(limit).all()

    # ... keep your existing return logic below ...
    data_list = []
    for m in messages:
        data_list.append({
            "message_id": m.message_id,
            "from": m.from_msisdn,
            "to": m.to_msisdn,
            "ts": m.ts,
            "text": m.text
        })

    return {
        "data": data_list,
        "total": total_count,
        "limit": limit,
        "offset": offset
    }
# --- GET /stats (Analytics) ---
@app.get("/stats")
def get_stats(db: Session = Depends(get_db)):
    # 1. Total Messages
    total_count = db.query(func.count(Message.message_id)).scalar()

    # 2. Total Unique Senders
    senders_count = db.query(func.count(distinct(Message.from_msisdn))).scalar()

    # 3. First and Last Message Timestamps
    # We use func.min and func.max to get the time range
    time_stats = db.query(
        func.min(Message.ts), 
        func.max(Message.ts)
    ).first()
    
    first_ts = time_stats[0]
    last_ts = time_stats[1]

    # 4. Messages Per Sender (The Breakdown)
    # Using the same logic as before, but mapped to the required key name
    sender_stats = (
        db.query(Message.from_msisdn, func.count(Message.from_msisdn).label("count"))
        .group_by(Message.from_msisdn)
        .order_by(func.count(Message.from_msisdn).desc())
        .all()
    )

    # Format the list
    stats_list = []
    for row in sender_stats:
        stats_list.append({
            "sender": row[0],
            "count": row[1]
        })

    # 5. Return exactly what the evaluator asks for
    return {
        "total_messages": total_count,
        "senders_count": senders_count,
        "first_message_ts": first_ts,
        "last_message_ts": last_ts,
        "messages_per_sender": stats_list # Renamed from 'top_senders' to match requirement
    }
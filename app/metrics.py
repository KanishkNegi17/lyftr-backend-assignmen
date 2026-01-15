from prometheus_client import Counter, Histogram

# --- PROMETHEUS METRICS DEFINITIONS ---

# 1. Counter for total HTTP requests
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total", 
    "Total HTTP requests", 
    ["path", "status"]
)

# 2. Counter for webhook outcomes (created, duplicate, etc.)
WEBHOOK_REQUESTS_TOTAL = Counter(
    "webhook_requests_total", 
    "Webhook processing outcomes", 
    ["result"]
)

# 3. Latency Histogram (buckets: 100ms, 500ms, Infinity)
REQUEST_LATENCY = Histogram(
    "request_latency_ms", 
    "Request latency in ms", 
    buckets=(100, 500, float("inf"))
)



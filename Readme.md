# 🚀 Lyftr Backend API

This is a production-ready backend service built with **FastAPI**, **SQLAlchemy**, and **Docker**. It handles high-throughput message ingestion via webhooks, provides secure storage, and offers real-time analytics APIs.

---

## 🛠️ Getting Started

Follow these instructions to get the application up and running on your local machine for development and testing.

### 📋 Prerequisites

Ensure you have the following tools installed:
* **[Docker Desktop](https://www.docker.com/products/docker-desktop)** (with Docker Compose)
* **Make** (Optional, for shortcuts)

### ⚙️ Installation & Running

We have streamlined the build process using a `Makefile`. To build the Docker containers and start the services, simply run:


## 🏃‍♂️ How to Run

### 1. Start the Application
We use a `Makefile` to simplify the build process. Run the following command to build the Docker image and start the container in the background:

```bash
make up
```

Note: If you are on Windows or do not have make installed, use the standard Docker command:

```bash
docker compose up --build -d
```

### 2. Service URLs

Once the container is up, the API will be available at **http://localhost:8000.**

🔌 API Endpoints
| Endpoint         | Method | Description                                                   |
|------------------|--------|---------------------------------------------------------------|
| `/health/live`   | GET    | Liveness: Returns `200 OK` if the service is running.         |
| `/health/ready`  | GET    | Readiness: Returns `200 OK` if the database is connected.     |
| `/webhook`       | POST   | Ingest: Accepts messages (Requires HMAC signature).           |
| `/messages`      | GET    | List: Retrieve messages with pagination and filtering.        |
| `/stats`         | GET    | Analytics: View real-time message statistics.                 |
| `/metrics`       | GET    | Returns counters and histograms for monitoring.                 


## 🎯 How to Hit Endpoints

Below are the commands to interact with the API. You can run these directly in your terminal.

### 1. 🏥 Health Checks
Verify that the service is up and the database is ready.

```bash
# Check if the API is alive
curl -s "http://localhost:8000/health/live"
# Output: {"status": "alive"}

# Check if the Database connection is ready
curl -s "http://localhost:8000/health/ready"
# Output: {"status": "ready"}
```

### 2. 📨 Ingest Messages (Webhook)
Note: The /webhook endpoint requires a valid HMAC SHA256 signature in the X-Signature header.

We have provided a Python script to handle the signature generation automatically:

```bash
# Run the test script to send a secure message
python tests/test_webhook.py
```

### 3. 🔍 Filter Messages
Retrieve messages with pagination and filtering. Note: Phone numbers must be URL-encoded (e.g., + becomes %2B).

```bash
# Get messages from specific sender (limit to 5)
curl -s "http://localhost:8000/messages?from=%2B919876543210&limit=5"

# Get messages containing specific text
curl -s "http://localhost:8000/messages?q=Test"
```

### 4. 📊 View Analytics
See real-time aggregation statistics.

```bash
curl -s "http://localhost:8000/stats" | jq .
```
Tip: Pipe to jq for pretty-printed JSON output.



## 🏗️ Design Decisions

### 🔐 HMAC Verification Implementation
We implemented security on the `/webhook` endpoint to ensure message authenticity.

* **Raw Payload Hashing:** We generate the signature using the **raw bytes** of the request body (`await request.body()`) rather than the parsed JSON. This avoids discrepancies caused by whitespace or serialization differences.
* **Algorithm:** We utilize the standard **SHA-256** algorithm via Python's built-in `hashlib` library.
* **Timing Attack Prevention:** To verify the signature, we use `hmac.compare_digest(computed, received)`.
    * This function performs a **constant-time comparison**, ensuring that the time taken to reject a fake signature does not leak information about the secret key (mitigating timing attacks).
* **Validation Order:** Signature verification is performed **before** JSON parsing or database connection. This ensures invalid requests are rejected immediately (401 Unauthorized), saving server resources.


### 📄 Pagination Strategy
To handle potentially large datasets efficiently, we implemented a standard **Offset-Based Pagination** contract on the `/messages` endpoint.

* **Parameters:**
    * `limit`: Controls the page size (Default: 50). We strictly enforce a **maximum of 100** items per request to prevent database performance degradation from unconstrained queries.
    * `offset`: Specifies the number of records to skip (Default: 0).
* **Envelope Response Pattern:**
    * We chose not to return a raw JSON array. Instead, we wrap the results in a structured object containing both the `data` and pagination `metadata` (`total`, `limit`, `offset`).
    * **Benefit:** This allows the frontend client to easily calculate total pages and build UI pagination controls (e.g., "Page 1 of 10") without needing a separate API call.


### 📊 Analytics & Aggregation Strategy
For the `/stats` endpoint, we prioritized performance and memory efficiency by leveraging **Database-Side Aggregation** instead of processing data in the application layer.

* **SQL-Level Computation:**
    * Instead of fetching all message records into Python memory (which is O(N) and memory-intensive), we utilized SQLAlchemy's `func.count()`, `func.min()`, and `func.max()` to perform calculations directly within the database engine.
* **Efficient Grouping:**
    * The "Messages per Sender" breakdown is generated using a single SQL `GROUP BY` query. This allows the database to sort and aggregate thousands of records instantly, returning only the summary results to the API.
* **Distinct Counting:**
    * To accurately calculate the `senders_count`, we utilized `func.count(distinct(Message.from_msisdn))`. This ensures that multiple messages from the same phone number do not inflate the active user count.

### 📈 Prometheus Metrics (Observability)
To support production monitoring, the service exposes real-time metrics in the standard Prometheus exposition format.


#### 📊 Key Metrics Tracked
* **`http_requests_total`**: A counter tracking all incoming HTTP requests, labeled by `path` and `status` (e.g., 200, 401, 422).
* **`webhook_requests_total`**: A specific counter for webhook processing outcomes, labeled by `result` (e.g., `created`, `duplicate`, `invalid_signature`, `validation_error`).
* **`request_latency_ms`**: A histogram measuring request duration with predefined buckets for performance analysis.

#### ✅ Verification
You can verify the metrics are being generated correctly by running:
```bash
curl -s "http://localhost:8000/metrics" 
```


### 🔄 Idempotency & Duplicate Handling
To ensure data consistency in a distributed environment (where webhooks might be retried), we implemented strict **Idempotency**.

* **Database Constraints:** We enforce a `UNIQUE` constraint on the `message_id` column in the database.
* **Graceful Handling:** If a duplicate `message_id` is received:
    1. The database transaction is rolled back (`IntegrityError`).
    2. The API logs the event as a duplicate.
    3. We return a `200 OK` status (instead of an error).
    * *Why?* Webhook providers often treat non-200 responses as failures and will keep retrying. Acknowledging receipt stops the retry loop while preventing duplicate data storage.



### 📝 Observability (JSON Logging)
We replaced standard text logging with **Structured JSON Logging** using custom middleware.

* **Machine-Readable:** Logs are output as valid JSON objects containing timestamp, log level, request path, status code, and latency.
* **Context-Aware:** The middleware automatically injects request-specific context (like `message_id` or `dup` status) into the log entry.
* **Benefit:** This format is essential for modern observability stacks (like Datadog, Splunk, or CloudWatch), allowing for instant filtering and aggregation of logs without complex regex parsing.



## 📂 Project Structure

```text
lyftr-backend/
├── app/
│   ├── __init__.py
│   ├── main.py            # Application Entrypoint & Middleware
│   ├── models.py          # Database Models & Pydantic Logic
│   ├── storage.py         # DB Connection Logic
│   ├── config.py          # Environment Configuration
│   ├── logging_utils.py   # NEW: Structured JSON Logging setup
│   └── metrics.py         # NEW: Prometheus Counter/Histogram definitions
├── tests/
│   ├── __init__.py        # NEW: Essential for pytest discovery
│   ├── test_webhook.py    # Test: Security & Idempotency
│   ├── test_messages.py   # Test: Pagination & Filtering
│   └── test_stats.py      # Test: Analytics Logic
├── data/                  # SQLite Database Volume
├── Dockerfile             # Container Definition
├── docker-compose.yml     # Service Orchestration
├── Makefile               # Build & Run Shortcuts
└── requirements.txt       # Python Dependencies
```


## 🛠️ Setup Used
* **IDE:** VSCode
* **AI Assistance:** Google Gemini
* **Environment:** Local Python + Docker
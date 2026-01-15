# 1. Base image: Use a lightweight Python version
FROM python:3.11-slim

# 2. Set environment variables to keep Python clean
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# 3. Create and set the work directory inside the container
WORKDIR /app
RUN mkdir -p /data
# 4. Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5. Copy the rest of your application code
COPY . .

# 6. Command to run the app
# We listen on 0.0.0.0 so the outside world can reach the container
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
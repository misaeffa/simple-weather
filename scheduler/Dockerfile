FROM python:3.11-slim

WORKDIR /app

# Copy root requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy shared modules and scheduler code
COPY ./shared /app/shared
COPY ./scheduler /app/scheduler

# Entry point
CMD ["python", "/app/scheduler/main.py"]

FROM python:3.11-slim

WORKDIR /app

# Copy root requirements (not api/requirements.txt!)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy shared modules and bot code
COPY ./shared /app/shared
COPY ./bot /app/bot

# Entry point
CMD ["python", "/app/bot/main.py"]

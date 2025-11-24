FROM python:3.11-slim

WORKDIR /app

# Copy requirements and install dependencies
COPY ./api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy shared modules (required for imports)
COPY ./shared /app/shared

# Copy API code
COPY ./api /app/api

# Expose port
EXPOSE 8000

# Run FastAPI with uvicorn
CMD ["python", "/app/api/main.py"]

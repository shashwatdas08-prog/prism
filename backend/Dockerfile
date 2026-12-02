FROM python:3.11-slim

WORKDIR /app

# Install system dependencies (minimal for pip install)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential gcc && \
    rm -rf /var/lib/apt-get/list/*

# Install Python dependencies
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source
COPY backend /app

# Expose port 7860 (Hugging Face Spaces Free CPU Tier)
EXPOSE 7860

# Run the FastAPI application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
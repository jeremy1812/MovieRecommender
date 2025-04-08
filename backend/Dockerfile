# This script creates a Dockerfile for a Python application.
# It uses the official Python 3.9 image, sets the working directory to /app,
FROM python:3.9-slim

WORKDIR /app

# Install curl for health checks
RUN apt-get update && apt-get install -y curl && apt-get clean

# Installer dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Ensure proper environment for Cloud Run
ENV PORT=8080

# Expose the port
EXPOSE 8080

# Start the application with gunicorn for production
CMD exec gunicorn --bind :$PORT --workers 1 --threads 8 --timeout 0 app:app

FROM python:3.9-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Make port available to the world outside the container
ENV PORT=8501

# Expose the port
EXPOSE 8501

# Run the Streamlit application
CMD streamlit run app.py --server.port=$PORT --server.address=0.0.0.0

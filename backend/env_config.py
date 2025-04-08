import os

# Load configuration from environment variables
BIGQUERY_PROJECT_ID = os.getenv("BIGQUERY_PROJECT_ID", "feisty-reporter-452815-r5")
BIGQUERY_DATASET = os.getenv("BIGQUERY_DATASET", "Lab5dataset")
ELASTICSEARCH_HOST = os.getenv("ELASTICSEARCH_HOST", "localhost")
ELASTICSEARCH_PORT = os.getenv("ELASTICSEARCH_PORT", "9200")
TMDB_API_KEY = os.getenv("TMDB_API_KEY", "your-default-api-key")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:8501")

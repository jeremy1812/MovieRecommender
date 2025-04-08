from flask import Flask, jsonify, request, render_template_string, redirect
from flask_cors import CORS, cross_origin
import os
import json
import time
from google.cloud import bigquery
from elasticsearch import Elasticsearch
import requests
import logging
from urllib.parse import urlencode

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load configuration from environment variables
BIGQUERY_PROJECT_ID = os.getenv("BIGQUERY_PROJECT_ID", "feisty-reporter-452815-r5")
BIGQUERY_DATASET = os.getenv("BIGQUERY_DATASET", "Lab5dataset")
GOOGLE_APPLICATION_CREDENTIALS = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "/app/feisty-reporter-452815-r5-417083de362b.json")
ELASTICSEARCH_HOST = os.getenv("ELASTICSEARCH_HOST", "localhost")
ELASTICSEARCH_PORT = os.getenv("ELASTICSEARCH_PORT", "9200")
TMDB_API_KEY = os.getenv("TMDB_API_KEY", "eyJhbGciOiJIUzI1NiJ9.eyJhdWQiOiI4NzYzODFmMTVjZDIyYjY3ZTQxNGFkMGU5YWFhYmM2ZiIsIm5iZiI6MTc0MDA2NjQ5OS44MzAwMDAyLCJzdWIiOiI2N2I3NGVjM2IzZjhmYjI3YzQxYTI5ZTciLCJzY29wZXMiOlsiYXBpX3JlYWQiXSwidmVyc2lvbiI6MX0.42BH8pppyyf3iJWGydJemUayM1QU3K3TuFYBof_wYYY")
STREAMLIT_URL = os.getenv("STREAMLIT_URL", "http://frontend:8501" if os.environ.get("ENVIRONMENT") == "production" else "http://localhost:8501")
# Elasticsearch index name
ELASTICSEARCH_INDEX = "movies_index"

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}}, supports_credentials=True)

# Initialize BigQuery client
client = bigquery.Client(project=BIGQUERY_PROJECT_ID)

# Initialize Elasticsearch
try:
    es = Elasticsearch([f'http://{ELASTICSEARCH_HOST}:{ELASTICSEARCH_PORT}'])
    if not es.ping():
        logger.warning("Cannot connect to Elasticsearch. Autocomplete feature may not work properly.")
except Exception as e:
    logger.error(f"Elasticsearch error: {e}")
    es = None

# Headers for TMDB API
TMDB_HEADERS = {
    "Authorization": f"Bearer {TMDB_API_KEY}",
    "Content-Type": "application/json;charset=utf-8"
}

def get_tmdb_info(tmdb_id):
    """Get movie information from TMDB API"""
    if not tmdb_id:
        return None
    
    try:
        # First try with bearer token
        tmdb_response = requests.get(
            f"https://api.themoviedb.org/3/movie/{tmdb_id}",
            headers=TMDB_HEADERS
        )
        
        # If that fails, try with API key in query string as fallback
        if tmdb_response.status_code != 200:
            tmdb_response = requests.get(
                f"https://api.themoviedb.org/3/movie/{tmdb_id}?api_key={TMDB_API_KEY}"
            )
        
        if tmdb_response.status_code == 200:
            return tmdb_response.json()
        else:
            logger.error(f"TMDB API error: {tmdb_response.status_code} - {tmdb_response.text}")
            return None
    except Exception as e:
        logger.error(f"Error fetching TMDB data: {str(e)}")
        return None

@app.route('/health', methods=['GET'])
def health_check():
    """Simple health check endpoint."""
    return jsonify({"status": "ok"})

# Update the search_movies function to handle movieId parameter

@app.route('/search', methods=['GET'])
def search_movies():
    """
    Search for movies in BigQuery.
    If movieId is provided, returns just that movie.
    If query is empty, returns popular movies ordered by rating.
    If not, performs a case-insensitive search on titles.
    """
    movie_id = request.args.get('movieId')
    query_str = request.args.get('query', '')
    min_rating = request.args.get('min_rating', 0)

    try:
        min_rating = float(min_rating)
    except ValueError:
        min_rating = 0
    
    if movie_id:
        # Search by movie ID
        query = f"""
        SELECT
            m.movieId,
            m.title,
            m.genres,
            COALESCE(r.avg_rating, 0) AS rating,
            l.tmdbId,
            l.imdbId
        FROM `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.movies` AS m
        LEFT JOIN (
          SELECT movieId, COALESCE(AVG(rating_im) * 10, 0) AS avg_rating
          FROM `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.ratings`
          GROUP BY movieId
        ) AS r ON m.movieId = r.movieId
        LEFT JOIN `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.links` AS l ON m.movieId = l.movieId
        WHERE m.movieId = {movie_id}
        LIMIT 1;
        """
    
    elif not query_str:
        # Return popular movies if no query, with rating filter
        query = f"""
        SELECT
            m.movieId,
            m.title,
            m.genres,
            COALESCE(r.avg_rating, 0) AS rating,
            l.tmdbId,
            l.imdbId
        FROM `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.movies` AS m
        LEFT JOIN (
          SELECT movieId, COALESCE(AVG(rating_im) * 10, 0) AS avg_rating
          FROM `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.ratings`
          GROUP BY movieId
        ) AS r ON m.movieId = r.movieId
        LEFT JOIN `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.links` AS l ON m.movieId = l.movieId
        WHERE COALESCE(r.avg_rating, 0) >= {min_rating}
        ORDER BY rating DESC
        LIMIT 20;
        """
    else:
        # Search by title with rating filter
        query = f"""
        SELECT
            m.movieId,
            m.title,
            m.genres,
            COALESCE(r.avg_rating, 0) AS rating,
            l.tmdbId,
            l.imdbId
        FROM `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.movies` AS m
        LEFT JOIN (
          SELECT movieId, COALESCE(AVG(rating_im) * 10, 0) AS avg_rating
          FROM `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.ratings`
          GROUP BY movieId
        ) AS r ON m.movieId = r.movieId
        LEFT JOIN `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.links` AS l ON m.movieId = l.movieId
        WHERE LOWER(m.title) LIKE LOWER('%{query_str}%')
        AND COALESCE(r.avg_rating, 0) >= {min_rating}
        LIMIT 20;
        """
    
    try:
        query_job = client.query(query)
        results = [dict(row) for row in query_job]
        
        # Add poster URLs from TMDB
        for movie in results:
            tmdb_id = movie.get('tmdbId')
            tmdb_data = get_tmdb_info(tmdb_id)
            
            if tmdb_data:
                movie['poster_path'] = f"https://image.tmdb.org/t/p/w500{tmdb_data.get('poster_path')}" if tmdb_data.get('poster_path') else None
                movie['tmdb_rating'] = tmdb_data.get('vote_average', 0)
            else:
                movie['poster_path'] = None
                movie['tmdb_rating'] = 0
                
        return jsonify(results)
    
    except Exception as e:
        logger.error(f"Error searching movies: {e}")
        return jsonify({"error": str(e)}), 500

# Function to check and create Elasticsearch index
def ensure_index_exists():
    """Create the Elasticsearch index with appropriate mappings if it doesn't exist."""
    if not es or not es.ping():
        logger.warning("Elasticsearch not available. Skipping index creation.")
        return False
    
    # Check if index exists
    if es.indices.exists(index=ELASTICSEARCH_INDEX):
        logger.info(f"Index {ELASTICSEARCH_INDEX} already exists.")
        return True
    
    # Define mapping for search-as-you-type
    mapping = {
        "settings": {
            "analysis": {
                "analyzer": {
                    "autocomplete": {
                        "tokenizer": "autocomplete_tokenizer",
                        "filter": ["lowercase"]
                    },
                    "autocomplete_search": {
                        "tokenizer": "lowercase",
                        "filter": ["lowercase"]
                    }
                },
                "tokenizer": {
                    "autocomplete_tokenizer": {
                        "type": "edge_ngram",
                        "min_gram": 1,
                        "max_gram": 20,
                        "token_chars": ["letter", "digit"]
                    }
                }
            },
            "max_ngram_diff": 19
        },
        "mappings": {
            "properties": {
                "movieId": {"type": "long"},
                "title": {
                    "type": "text",
                    "analyzer": "autocomplete",
                    "search_analyzer": "autocomplete_search",
                    "fields": {
                        "keyword": {"type": "keyword"},
                        "completion": {"type": "completion"}
                    }
                },
                "genres": {"type": "keyword"}
            }
        }
    }
    
    try:
        # Create the index with the mapping
        response = es.indices.create(index=ELASTICSEARCH_INDEX, body=mapping)
        logger.info(f"Created index {ELASTICSEARCH_INDEX}: {response}")
        return True
    except Exception as e:
        logger.error(f"Error creating Elasticsearch index: {e}")
        return False

@app.route('/autocomplete', methods=['GET'])
def autocomplete():
    """
    Elasticsearch autocomplete endpoint for movie titles.
    Enhanced with search-as-you-type capabilities.
    """
    query_str = request.args.get('query', '')
    
    if not query_str or len(query_str) < 2:  # Only search if at least 2 characters
        return jsonify([])
    
    try:
        if es and es.ping():
            # Ensure index exists first
            if not es.indices.exists(index=ELASTICSEARCH_INDEX):
                # Try to create index and index movies
                ensure_index_exists()
                index_movies_from_bigquery()
            
            # Optimized search-as-you-type query with multiple components
            search_body = {
                "size": 10,
                "query": {
                    "bool": {
                        "should": [
                            # Exact prefix matches (highest boost)
                            {
                                "match_phrase_prefix": {
                                    "title": {
                                        "query": query_str,
                                        "boost": 10,
                                        "max_expansions": 50
                                    }
                                }
                            },
                            # Fuzzy matching for typo tolerance
                            {
                                "match": {
                                    "title": {
                                        "query": query_str,
                                        "fuzziness": "AUTO",
                                        "boost": 3
                                    }
                                }
                            },
                            # Edge n-gram matching for partial words
                            {
                                "match": {
                                    "title": {
                                        "query": query_str,
                                        "operator": "OR",
                                        "boost": 2
                                    }
                                }
                            },
                            # Wildcard for flexible matching (lowest boost)
                            {
                                "wildcard": {
                                    "title": {
                                        "value": f"*{query_str}*",
                                        "boost": 1
                                    }
                                }
                            }
                        ]
                    }
                },
                "highlight": {
                    "fields": {
                        "title": {
                            "pre_tags": ["<strong>"],
                            "post_tags": ["</strong>"]
                        }
                    }
                }
            }
            
            # Execute the search
            try:
                search_result = es.search(
                    index=ELASTICSEARCH_INDEX,
                    body=search_body
                )
                
                # Extract movie details with highlighted text
                suggestions = []
                for hit in search_result.get("hits", {}).get("hits", []):
                    source = hit.get("_source", {})
                    
                    # Get the highlighted title if available
                    highlighted_title = None
                    if "highlight" in hit and "title" in hit["highlight"]:
                        highlighted_title = hit["highlight"]["title"][0]
                    
                    suggestions.append({
                        "title": source.get("title", ""),
                        "movieId": source.get("movieId", ""),
                        "genres": source.get("genres", ""),
                        "value": source.get("title", ""),  # For compatibility
                        "highlighted": highlighted_title,
                        "score": hit.get("_score", 0)
                    })
                
                # Sort by score descending
                suggestions.sort(key=lambda x: x.get("score", 0), reverse=True)
                
                # Enrichissement avec TMDB (déplacé ici, avant le return)
                enriched_suggestions = []
                for movie in suggestions:
                    # Rechercher les liens pour obtenir le tmdbId
                    query = f"""
                    SELECT tmdbId, imdbId
                    FROM `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.links`
                    WHERE movieId = {movie['movieId']}
                    LIMIT 1
                    """
                    
                    try:
                        query_job = client.query(query)
                        results = list(query_job)
                        
                        tmdb_id = results[0].tmdbId if results else None
                        
                        # Si nous avons un tmdbId, obtenir les infos TMDB
                        tmdb_data = get_tmdb_info(tmdb_id) if tmdb_id else None
                        
                        # Enrichir le film avec les données TMDB
                        if tmdb_data:
                            movie['tmdbId'] = tmdb_id
                            movie['poster_path'] = f"https://image.tmdb.org/t/p/w500{tmdb_data.get('poster_path')}" if tmdb_data.get('poster_path') else None
                            movie['tmdb_rating'] = tmdb_data.get('vote_average', 0)
                        
                        enriched_suggestions.append(movie)
                        
                    except Exception as e:
                        logger.error(f"Error enriching movie {movie['movieId']}: {e}")
                        # Ajoutons le film même sans enrichissement
                        enriched_suggestions.append(movie)
                
                return jsonify(enriched_suggestions)
            except Exception as e:
                logger.error(f"Error searching Elasticsearch: {e}")
                return jsonify([])
        else:
            logger.warning("Elasticsearch not available")
            return jsonify([])
    except Exception as e:
        logger.error(f"Autocomplete error: {e}")
        return jsonify([])
            
                # Fall back to BigQuery
        
        # Fallback to BigQuery if Elasticsearch fails
        query = f"""
        SELECT movieId, title, genres
        FROM `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.movies`
        WHERE LOWER(title) LIKE LOWER('%{query_str}%')
        ORDER BY 
            CASE
                WHEN LOWER(title) LIKE LOWER('{query_str}%') THEN 1
                WHEN LOWER(title) LIKE LOWER('% {query_str}%') THEN 2
                ELSE 3
            END,
            LENGTH(title) ASC
        LIMIT 10
        """
        
        query_job = client.query(query)
        results = [{"title": row.title, "movieId": row.movieId, "genres": row.genres, "value": row.title} for row in query_job]
        return jsonify(results)
            
    except Exception as e:
        logger.error(f"Autocomplete error: {e}")
        return jsonify([])

def index_movies_from_bigquery():
    """Index all movies from BigQuery to Elasticsearch."""
    if not es or not es.ping():
        logger.warning("Elasticsearch not available. Skipping indexing.")
        return False
    
    try:
        # Query to get all movies
        query = f"""
        SELECT 
            m.movieId, 
            m.title, 
            m.genres
        FROM `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.movies` AS m
        LIMIT 10000
        """
        
        query_job = client.query(query)
        results = query_job.result()
        
        # Prepare bulk indexing data
        bulk_data = []
        for row in results:
            # Add index action
            bulk_data.append({"index": {"_index": ELASTICSEARCH_INDEX, "_id": row.movieId}})
            
            # Add document data
            bulk_data.append({
                "movieId": row.movieId,
                "title": row.title,
                "genres": row.genres
            })
            
            # Process in batches of 1000 documents
            if len(bulk_data) >= 2000:  # 1000 documents = 2000 actions
                if bulk_data:
                    es.bulk(body=bulk_data, refresh=True)
                    logger.info(f"Indexed batch of {len(bulk_data) // 2} movies")
                bulk_data = []
        
        # Index any remaining documents
        if bulk_data:
            es.bulk(body=bulk_data, refresh=True)
            logger.info(f"Indexed final batch of {len(bulk_data) // 2} movies")
        
        return True
        
    except Exception as e:
        logger.error(f"Error indexing movies: {e}")
        return False

@app.route('/index_movies', methods=['POST'])
def index_movies_endpoint():
    """Endpoint to manually trigger movie indexing."""
    try:
        # Ensure index exists with correct mapping
        if not ensure_index_exists():
            return jsonify({"status": "error", "message": "Failed to create index"}), 500
        
        # Index the movies
        if index_movies_from_bigquery():
            return jsonify({"status": "success", "message": "Movies indexed successfully"})
        else:
            return jsonify({"status": "error", "message": "Failed to index movies"}), 500
    
    except Exception as e:
        logger.error(f"Error in index_movies endpoint: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/recommend', methods=['GET'])
def recommend_for_user():
    """
    Get recommendations for a known user.
    """
    user_id = request.args.get('userId')
    
    if not user_id:
        return jsonify({"error": "userId parameter is required"}), 400
    
    try:
        # Use the MF model to get recommendations
        query = f"""
        SELECT
            r.movieId,
            r.predicted_rating_im_confidence,
            m.title,
            m.genres,
            l.tmdbId,
            l.imdbId
        FROM ML.RECOMMEND(
            MODEL `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.first-MF-model`,
            (SELECT CAST({user_id} AS INT64) AS userId)
        ) AS r
        JOIN `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.movies` AS m ON r.movieId = m.movieId
        LEFT JOIN `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.links` AS l ON r.movieId = l.movieId
        LIMIT 12;
        """
        
        query_job = client.query(query)
        results = [dict(row) for row in query_job]
        
        # Add poster URLs from TMDB
        for movie in results:
            tmdb_id = movie.get('tmdbId')
            tmdb_data = get_tmdb_info(tmdb_id)
            
            if tmdb_data:
                movie['poster_path'] = f"https://image.tmdb.org/t/p/w500{tmdb_data.get('poster_path')}" if tmdb_data.get('poster_path') else None
                movie['tmdb_rating'] = tmdb_data.get('vote_average', 0)
            else:
                movie['poster_path'] = None
                movie['tmdb_rating'] = 0
        
        return jsonify(results)
    
    except Exception as e:
        logger.error(f"Error recommending for user {user_id}: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/cold_recommend', methods=['POST'])
def cold_recommend():
    """
    Get recommendations for a new (cold-start) user based on selected movies.
    """
    data = request.get_json()
    
    if not data or 'selected_movies' not in data:
        return jsonify({"error": "Request must include selected_movies"}), 400
    
    selected_movies = data['selected_movies']
    
    if not selected_movies:
        return jsonify({"error": "At least one movie must be selected"}), 400
    
    try:
        # Convert movie IDs to strings for SQL query
        movie_ids_str = ', '.join([str(movie_id) for movie_id in selected_movies])
        
        # Find similar users who rated these movies highly
        similar_users_query = f"""
        WITH user_counts AS (
            SELECT 
                userId, 
                COUNT(*) AS common_count
            FROM `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.ratings`
            WHERE movieId IN ({movie_ids_str})
              AND rating_im >= 0.8
            GROUP BY userId
        )
        SELECT 
            userId,
            common_count
        FROM user_counts
        ORDER BY common_count DESC
        LIMIT 5;
        """
        
        query_job = client.query(similar_users_query)
        similar_users = list(query_job)
        
        if not similar_users:
            return jsonify({"error": "No similar users found"}), 404
        
        # Get the most similar user
        most_similar_user_id = similar_users[0].userId
        
        # Get recommendations for the most similar user
        recommendations_query = f"""
        SELECT
            r.movieId,
            r.predicted_rating_im_confidence,
            m.title,
            m.genres,
            l.tmdbId,
            l.imdbId
        FROM ML.RECOMMEND(
            MODEL `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.first-MF-model`,
            (SELECT CAST({most_similar_user_id} AS INT64) AS userId)
        ) AS r
        JOIN `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.movies` AS m ON r.movieId = m.movieId
        LEFT JOIN `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.links` AS l ON r.movieId = l.movieId
        WHERE r.movieId NOT IN ({movie_ids_str})  -- Exclude already selected movies
        LIMIT 12;
        """
        
        query_job = client.query(recommendations_query)
        results = [dict(row) for row in query_job]
        
        # Add poster URLs from TMDB
        for movie in results:
            tmdb_id = movie.get('tmdbId')
            tmdb_data = get_tmdb_info(tmdb_id)
            
            if tmdb_data:
                movie['poster_path'] = f"https://image.tmdb.org/t/p/w500{tmdb_data.get('poster_path')}" if tmdb_data.get('poster_path') else None
                movie['tmdb_rating'] = tmdb_data.get('vote_average', 0)
            else:
                movie['poster_path'] = None
                movie['tmdb_rating'] = 0
        
        return jsonify(results)
    
    except Exception as e:
        logger.error(f"Error generating cold-start recommendations: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/movie_details', methods=['GET'])
def movie_details():
    """
    Get detailed information about a movie from TMDB.
    """
    tmdb_id = request.args.get('tmdbId')
    
    if not tmdb_id:
        return jsonify({"error": "tmdbId parameter is required"}), 400
    
    try:
        # Get basic movie details using new helper function
        movie_data = get_tmdb_info(tmdb_id)
        
        if not movie_data:
            return jsonify({"error": "Could not fetch movie details from TMDB"}), 500
        
        # Get credits information
        credits_response = requests.get(
            f"https://api.themoviedb.org/3/movie/{tmdb_id}/credits",
            headers=TMDB_HEADERS
        )
        
        # If that fails, try with API key in query string
        if credits_response.status_code != 200:
            credits_response = requests.get(
                f"https://api.themoviedb.org/3/movie/{tmdb_id}/credits?api_key={TMDB_API_KEY}"
            )
        
        credits_data = credits_response.json() if credits_response.status_code == 200 else {}
        
        # Get videos information
        videos_response = requests.get(
            f"https://api.themoviedb.org/3/movie/{tmdb_id}/videos",
            headers=TMDB_HEADERS
        )
        
        # If that fails, try with API key in query string
        if videos_response.status_code != 200:
            videos_response = requests.get(
                f"https://api.themoviedb.org/3/movie/{tmdb_id}/videos?api_key={TMDB_API_KEY}"
            )
        
        videos_data = videos_response.json() if videos_response.status_code == 200 else {}
        
        # Extract the most important information
        result = {
            "id": movie_data.get("id"),
            "title": movie_data.get("title"),
            "overview": movie_data.get("overview"),
            "poster_path": f"https://image.tmdb.org/t/p/w500{movie_data.get('poster_path')}" if movie_data.get("poster_path") else None,
            "backdrop_path": f"https://image.tmdb.org/t/p/original{movie_data.get('backdrop_path')}" if movie_data.get("backdrop_path") else None,
            "release_date": movie_data.get("release_date"),
            "runtime": movie_data.get("runtime"),
            "vote_average": movie_data.get("vote_average"),
            "vote_count": movie_data.get("vote_count"),
            "genres": [genre.get("name") for genre in movie_data.get("genres", [])],
            "directors": [
                {"name": crew.get("name"), "id": crew.get("id")}
                for crew in credits_data.get("crew", [])
                if crew.get("job") == "Director"
            ],
            "cast": [
                {"name": cast.get("name"), "character": cast.get("character"), "id": cast.get("id")}
                for cast in credits_data.get("cast", [])[:5]  # Get top 5 cast members
            ],
            "trailer": next(
                (
                    f"https://www.youtube.com/watch?v={video.get('key')}"
                    for video in videos_data.get("results", [])
                    if video.get("type") == "Trailer" and video.get("site") == "YouTube"
                ),
                None
            )
        }
        
        return jsonify(result)
    
    except Exception as e:
        logger.error(f"Error fetching movie details for TMDB ID {tmdb_id}: {e}")
        return jsonify({"error": str(e)}), 500

# HTML for the real-time search page - NO IMAGES
SEARCH_HTML = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Movie Search</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: transparent;
        }
        
        .search-container {
            max-width: 700px;
            margin: 0 auto;
            position: relative;
        }
        
        .search-input {
            width: 100%;
            padding: 15px 20px 15px 50px;
            font-size: 18px;
            border: 2px solid #dfe1e5;
            border-radius: 24px;
            box-shadow: 0 1px 6px rgba(32, 33, 36, 0.1);
            background-image: url('data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="%239AA0A6" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>');
            background-repeat: no-repeat;
            background-position: 16px center;
            transition: all 0.3s;
        }
        
        .search-input:focus {
            outline: none;
            box-shadow: 0 1px 12px rgba(32, 33, 36, 0.2);
            border-color: #4285f4;
        }
        
        .search-results {
            position: absolute;
            top: 100%;
            left: 0;
            right: 0;
            background: white;
            border-radius: 8px;
            box-shadow: 0 4px 12px rgba(32, 33, 36, 0.2);
            margin-top: 8px;
            max-height: 400px;
            overflow-y: auto;
            z-index: 1000;
            display: none;
        }
        
        .search-result {
            display: flex;
            align-items: center;
            padding: 12px 16px;
            border-bottom: 1px solid #f1f3f4;
            cursor: pointer;
            transition: background-color 0.2s;
        }
        
        .search-result:hover {
            background-color: #f8f9fa;
        }
        
        .search-result:last-child {
            border-bottom: none;
        }
        
        .search-result-info {
            flex: 1;
            padding-left: 10px;
        }
        
        .search-result-title {
            font-weight: 500;
            margin-bottom: 4px;
        }
        
        .search-result-title strong {
            color: #1a73e8;
        }
        
        .search-result-genres {
            font-size: 13px;
            color: #5f6368;
        }
        
        .search-result-add {
            background-color: #1a73e8;
            color: white;
            border: none;
            border-radius: 4px;
            padding: 6px 12px;
            font-size: 14px;
            cursor: pointer;
            transition: background-color 0.2s;
        }
        
        .search-result-add:hover {
            background-color: #1557b0;
        }
        
        .no-results {
            padding: 16px;
            text-align: center;
            color: #5f6368;
        }
        
        .clear-search {
            position: absolute;
            right: 16px;
            top: 50%;
            transform: translateY(-50%);
            background: none;
            border: none;
            color: #5f6368;
            font-size: 20px;
            cursor: pointer;
            display: none;
            line-height: 1;
            padding: 0;
            width: 24px;
            height: 24px;
        }
        
        .search-input:valid + .clear-search {
            display: block;
        }
        
        .status-message {
            margin-top: 10px;
            padding: 8px 12px;
            border-radius: 4px;
            font-size: 14px;
            display: none;
        }
        
        .status-message.success {
            background-color: #e6f4ea;
            color: #137333;
        }
        
        .status-message.error {
            background-color: #fce8e6;
            color: #c5221f;
        }
    </style>
</head>
<body>
    <div class="search-container">
        <input type="text" class="search-input" id="searchInput" placeholder="Search for movies as you type..." autocomplete="off" required>
        <button class="clear-search" id="clearSearch" aria-label="Clear search">&times;</button>
        <div class="search-results" id="searchResults"></div>
        <div class="status-message" id="statusMessage"></div>
    </div>

    <script>
        // DOM Elements
        const searchInput = document.getElementById('searchInput');
        const searchResults = document.getElementById('searchResults');
        const clearSearch = document.getElementById('clearSearch');
        const statusMessage = document.getElementById('statusMessage');
        
        // Debounce timeout
        let searchTimeout = null;
        
        // Function to show status message
        function showStatus(message, type = 'success') {
            statusMessage.textContent = message;
            statusMessage.className = `status-message ${type}`;
            statusMessage.style.display = 'block';
            
            // Auto-hide after 3 seconds
            setTimeout(() => {
                statusMessage.style.display = 'none';
            }, 3000);
        }
        
        // Function to search movies
        async function searchMovies(query) {
            try {
                console.log('Searching for:', query);
                const response = await fetch(`/autocomplete?query=${encodeURIComponent(query)}`);
                
                if (!response.ok) {
                    throw new Error(`API error: ${response.status}`);
                }
                
                const data = await response.json();
                console.log('Results:', data);
                return data;
            } catch (error) {
                console.error('Error searching movies:', error);
                showStatus(`Error searching: ${error.message}`, 'error');
                return [];
            }
        }
        
        // Function to add a movie to selection
        function addMovie(movieId, title, genres) {
            try {
                console.log('Adding movie:', { movieId, title, genres });
                
                // Create a simpler approach without Base64
                const streamlitUrl = `${window.location.protocol}//${window.location.hostname === "localhost" ? "localhost:8501" : window.location.hostname}`;
                
                // Format genres correctly if it's an array
                let genresStr = genres;
                if (Array.isArray(genres)) {
                    genresStr = genres.join(',');
                }
                
                // Use multiple parameters with proper encoding
                const params = new URLSearchParams();
                params.append('add_movie', 'true');
                params.append('movie_id', movieId);
                params.append('movie_title', title);
                params.append('movie_genres', genresStr);
                params.append('t', Date.now());
                
                const url = `${streamlitUrl}?${params.toString()}`;
                
                console.log('Redirecting to Streamlit with params:', url);
                
                // Redirect to Streamlit
                window.parent.location.href = url;
                
            } catch (error) {
                console.error('Error adding movie:', error);
                showStatus(`Error adding movie: ${error.message}`, 'error');
            }
        }
        
        // Function to display search results
        function displayResults(results) {
            // Clear previous results
            searchResults.innerHTML = '';
            
            // Hide results if empty
            if (!results || results.length === 0) {
                searchResults.style.display = 'none';
                return;
            }
            
            // Check if we have any results
            if (results.length === 0) {
                searchResults.innerHTML = '<div class="no-results">No movies found matching your search</div>';
                searchResults.style.display = 'block';
                return;
            }
            
            // Create result items
            results.forEach(movie => {
                const resultItem = document.createElement('div');
                resultItem.className = 'search-result';
                
                // Use highlighted title if available, otherwise use regular title
                const displayTitle = movie.highlighted || movie.title;
                
                // Format genres
                let genres = movie.genres;
                if (Array.isArray(genres)) {
                    genres = genres.join(', ');
                }
                
                // Create HTML for the result - NO IMAGES
                resultItem.innerHTML = `
                    <div class="search-result-info">
                        <div class="search-result-title">${displayTitle}</div>
                        <div class="search-result-genres">${genres}</div>
                    </div>
                `;
                
                // Add click handler for the entire result
                resultItem.addEventListener('click', () => {
                    // Set input value to selected movie
                    searchInput.value = movie.title;
                    // Hide results
                    searchResults.style.display = 'none';
                    // Fetch full movie details and display it
                    fetchAndDisplayMovie(movie.movieId);
                });
                
                searchResults.appendChild(resultItem);
            });
            
            // Show results
            searchResults.style.display = 'block';
        }
        
        // Search as you type
        searchInput.addEventListener('input', () => {
            const query = searchInput.value.trim();
            
            // Clear any previous timeout
            if (searchTimeout) {
                clearTimeout(searchTimeout);
            }
            
            // If query is empty, hide results
            if (!query) {
                searchResults.style.display = 'none';
                return;
            }
            
            // Debounce API calls (300ms)
            searchTimeout = setTimeout(async () => {
                if (query.length >= 2) {
                    const results = await searchMovies(query);
                    displayResults(results);
                } else {
                    searchResults.style.display = 'none';
                }
            }, 300);
        });
        
        // Clear search button
        clearSearch.addEventListener('click', () => {
            searchInput.value = '';
            searchResults.style.display = 'none';
            searchInput.focus();
        });
        
        // Close results when clicking outside
        document.addEventListener('click', (event) => {
            if (!event.target.closest('.search-container')) {
                searchResults.style.display = 'none';
            }
        });
        
        // Initial focus
        document.addEventListener('DOMContentLoaded', () => {
            searchInput.focus();
        });

        // Function to fetch and display movie details
        async function fetchAndDisplayMovie(movieId) {
            try {
                console.log('Fetching movie details for:', movieId);
                
                const streamlitUrl = `${window.location.protocol}//${window.location.hostname === "localhost" ? "localhost:8501" : window.location.hostname}`;
                
                const response = await fetch(`/search?movieId=${encodeURIComponent(movieId)}`);
                
                if (!response.ok) {
                    throw new Error(`API error: ${response.status}`);
                }
                
                const data = await response.json();
                if (data && data.length > 0) {
                    const movie = data[0];
                    
                    const params = new URLSearchParams();
                    params.append('display_movie', 'true');
                    params.append('movie_id', movie.movieId);
                    params.append('movie_title', movie.title);
                    params.append('movie_genres', typeof movie.genres === 'string' ? movie.genres : movie.genres.join(','));
                    if (movie.poster_path) params.append('poster_path', movie.poster_path);
                    if (movie.tmdb_rating) params.append('tmdb_rating', movie.tmdb_rating);
                    if (movie.tmdbId) params.append('tmdb_id', movie.tmdbId);  // Add this line
                    params.append('t', Date.now());
                    
                    window.parent.location.href = `${streamlitUrl}/?${params.toString()}`;
                }
            } catch (error) {
                console.error('Error fetching movie details:', error);
                showStatus(`Error fetching movie details: ${error.message}`, 'error');
            }
        }
    </script>
</body>
</html>
"""

# Route for the real-time search page
@app.route('/movie-search')
@cross_origin()  # Allow CORS specifically for this route
def movie_search():
    """Serve the search page with real-time suggestions."""
    return render_template_string(SEARCH_HTML)

# Route to handle movie addition and redirect to Streamlit
@app.route('/add_movie')
def add_movie_redirect():
    """Handle the movie selection and redirect to Streamlit."""
    try:
        # Get parameters from URL
        movie_id = request.args.get('movieId', '')
        title = request.args.get('title', '')
        genres = request.args.get('genres', '')
        
        # Log the request for debugging
        logger.info(f"Add movie request: movieId={movie_id}, title={title}, genres={genres}")
        
        # Use localhost:8501 for Streamlit URL that's accessible from the browser
        streamlit_host = os.environ.get("STREAMLIT_URL", "http://frontend:8501" if os.environ.get("ENVIRONMENT") == "production" else "http://localhost:8501")
        
        # Properly encode parameters
        params = {
            'add_movie': 'true',
            'movie_id': movie_id,
            'movie_title': title,
            'movie_genres': genres,
            't': str(int(time.time()))
        }
        
        # Create query string with proper URL encoding
        query_string = urlencode(params)
        
        # Create redirect URL with parameters
        redirect_url = f"{streamlit_host}/?{query_string}"
        
        # Log the redirect URL
        logger.info(f"Redirecting to: {redirect_url}")
        
        # Redirect to Streamlit
        return redirect(redirect_url)
    except Exception as e:
        logger.error(f"Error in add_movie endpoint: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/search_by_id', methods=['GET'])
def search_movie_by_id():
    """
    Search for a specific movie by its ID.
    Returns complete movie information including poster.
    """
    movie_id = request.args.get('movieId', '')
    
    if not movie_id:
        return jsonify({"error": "movieId parameter is required"}), 400
    
    try:
        # Query to get movie information
        query = f"""
        SELECT
            m.movieId,
            m.title,
            m.genres,
            l.tmdbId,
            l.imdbId
        FROM `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.movies` AS m
        LEFT JOIN `{BIGQUERY_PROJECT_ID}.{BIGQUERY_DATASET}.links` AS l ON m.movieId = l.movieId
        WHERE m.movieId = {movie_id}
        LIMIT 1;
        """
        
        query_job = client.query(query)
        results = [dict(row) for row in query_job]
        
        if not results:
            return jsonify([])
        
        # Add poster URLs from TMDB
        for movie in results:
            tmdb_id = movie.get('tmdbId')
            tmdb_data = get_tmdb_info(tmdb_id)
            
            if tmdb_data:
                movie['poster_path'] = f"https://image.tmdb.org/t/p/w500{tmdb_data.get('poster_path')}" if tmdb_data.get('poster_path') else None
                movie['tmdb_rating'] = tmdb_data.get('vote_average', 0)
            else:
                movie['poster_path'] = None
                movie['tmdb_rating'] = 0
                
        return jsonify(results)
    
    except Exception as e:
        logger.error(f"Error searching movie by ID: {e}")
        return jsonify({"error": str(e)}), 500

# Initialize the app - run when the application starts
with app.app_context():
    try:
        if es and es.ping():
            # Create index and index movies
            if ensure_index_exists():
                if not es.count(index=ELASTICSEARCH_INDEX).get('count', 0):
                    index_movies_from_bigquery()
                    logger.info("Initial movie indexing complete")
                else:
                    logger.info("Movies already indexed, skipping initial indexing")
    except Exception as e:
        logger.error(f"Error during initialization: {e}")

if __name__ == "__main__":
    # Run the Flask app on all interfaces at port 8080
    app.run(host="0.0.0.0", port=8080, debug=True)

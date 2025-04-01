from flask import Flask, request, jsonify
from google.cloud import bigquery
from elasticsearch import Elasticsearch

app = Flask(__name__)

# Configure BigQuery client
bq_client = bigquery.Client()

# Configure Elasticsearch client (replace with your Elasticsearch host URL)
es = Elasticsearch(hosts=["http://localhost:9200"])

@app.route('/autocomplete', methods=['GET'])
def autocomplete():
    """
    API endpoint for movie title autocomplete using Elasticsearch.
    Expects query parameter 'q'.
    """
    query = request.args.get("q", "")
    if not query:
        return jsonify({"suggestions": []})
    
    # Build the completion query for Elasticsearch on the 'title_suggest' field
    body = {
        "suggest": {
            "movie-suggest": {
                "prefix": query,
                "completion": {
                    "field": "title_suggest",
                    "fuzzy": {"fuzziness": "auto"},
                    "size": 10  # Maximum number of suggestions
                }
            }
        }
    }
    
    # Execute the search on Elasticsearch index 'movies'
    res = es.search(index="movies", body=body)
    
    # Extract suggestions from the result
    suggestions = []
    suggest_results = res.get("suggest", {}).get("movie-suggest", [])
    for entry in suggest_results:
        for option in entry.get("options", []):
            suggestions.append(option.get("text"))
    
    return jsonify({"suggestions": suggestions})

@app.route('/recommend-coldstart', methods=['POST'])
def recommend_coldstart():
    """
    API endpoint for cold start recommendations.
    Expects JSON body with key 'liked_movies' (a list of movie IDs liked by the new user).
    Returns the top 10 recommended movies.
    """
    data = request.get_json()
    liked_movies = data.get('liked_movies', [])  # Example: [1, 3, 5, 7]
    
    # Build the BigQuery SQL query with the new user's liked movies
    query = f"""
    WITH new_user_likes AS (
      SELECT movieId FROM UNNEST({liked_movies}) AS movieId
    ),
    similar_users AS (
      SELECT
        userId,
        COUNT(*) AS common_count
      FROM `PROJECT_ID.lab5_dataset.ml_small_ratings`
      WHERE movieId IN (SELECT movieId FROM new_user_likes)
      GROUP BY userId
      ORDER BY common_count DESC
      LIMIT 5
    ),
    similar_users_recommendations AS (
      SELECT
        userId,
        movieId,
        predicted_score
      FROM ML.RECOMMEND(
        MODEL `PROJECT_ID.lab5_dataset.first-MF-model`,
        (SELECT DISTINCT userId FROM similar_users)
      )
    ),
    aggregated_recommendations AS (
      SELECT
        movieId,
        AVG(predicted_score) AS avg_score
      FROM similar_users_recommendations
      GROUP BY movieId
    )
    SELECT
      a.movieId,
      m.title,
      a.avg_score
    FROM aggregated_recommendations a
    JOIN `PROJECT_ID.lab5_dataset.ml_small_movies` m
      ON a.movieId = m.movieId
    ORDER BY a.avg_score DESC
    LIMIT 10;
    """
    
    # Execute the query in BigQuery
    query_job = bq_client.query(query)
    results = query_job.result()
    
    recommendations = []
    for row in results:
        recommendations.append({
            "movieId": row.movieId,
            "title": row.title,
            "score": row.avg_score
        })
    
    return jsonify({"recommendations": recommendations})

if __name__ == '__main__':
    # Run the Flask app on port 8080
    app.run(host='0.0.0.0', port=8080)

from google.cloud import bigquery
import pandas as pd
import os

class BigQueryClient:
    def __init__(self):
        self.client = bigquery.Client()
        self.project_id = os.environ.get('GOOGLE_CLOUD_PROJECT')
        self.dataset_id = os.environ.get('BIGQUERY_DATASET', 'movie_recommendation')
        
    def find_similar_users(self, movie_ids):
        """
        Find users who have rated the given movies highly.
        Returns a list of user IDs ordered by similarity.
        """
        # Convert list to string for SQL
        movie_ids_str = ', '.join([str(id) for id in movie_ids])
        
        query = f"""
        WITH user_ratings AS (
            SELECT 
                userId,
                COUNT(CASE WHEN movieId IN ({movie_ids_str}) AND rating >= 4.0 THEN 1 END) AS matches,
                COUNT(DISTINCT movieId) AS total_ratings
            FROM 
                `{self.project_id}.{self.dataset_id}.ratings`
            GROUP BY 
                userId
            HAVING 
                matches > 0
        )
        SELECT 
            userId,
            matches,
            matches / total_ratings AS match_ratio
        FROM 
            user_ratings
        ORDER BY 
            matches DESC, match_ratio DESC
        LIMIT 50
        """
        
        query_job = self.client.query(query)
        results = query_job.result()
        
        similar_users = []
        for row in results:
            similar_users.append({
                'userId': row.userId,
                'matches': row.matches,
                'match_ratio': row.match_ratio
            })
            
        return similar_users
    
    def get_recommendations_for_similar_users(self, similar_users, already_liked_movie_ids, limit=10):
        """
        Get movie recommendations based on similar users.
        Returns a list of movie IDs.
        """
        if not similar_users:
            return []
            
        # Extract user IDs
        user_ids = [user['userId'] for user in similar_users[:10]]  # Use top 10 similar users
        user_ids_str = ', '.join([str(id) for id in user_ids])
        
        # Convert already liked movies to string for SQL
        already_liked_str = ', '.join([str(id) for id in already_liked_movie_ids])
        
        # Query to find highly rated movies by similar users
        query = f"""
        WITH similar_user_ratings AS (
            SELECT 
                movieId,
                AVG(rating) AS avg_rating,
                COUNT(DISTINCT userId) AS user_count
            FROM 
                `{self.project_id}.{self.dataset_id}.ratings`
            WHERE 
                userId IN ({user_ids_str})
                AND movieId NOT IN ({already_liked_str})
            GROUP BY 
                movieId
            HAVING 
                avg_rating >= 4.0
                AND user_count >= 2
        )
        SELECT 
            r.movieId,
            r.avg_rating,
            r.user_count
        FROM 
            similar_user_ratings r
        ORDER BY 
            r.user_count DESC, r.avg_rating DESC
        LIMIT {limit}
        """
        
        query_job = self.client.query(query)
        results = query_job.result()
        
        recommended_movie_ids = []
        for row in results:
            recommended_movie_ids.append(row.movieId)
            
        return recommended_movie_ids
    
    def get_movie_details(self, movie_ids):
        """
        Get details for the given movie IDs.
        Returns a list of movie objects.
        """
        if not movie_ids:
            return []
            
        # Convert to string for SQL
        movie_ids_str = ', '.join([str(id) for id in movie_ids])
        
        query = f"""
        SELECT 
            m.movieId,
            m.title,
            m.genres
        FROM 
            `{self.project_id}.{self.dataset_id}.movies` m
        WHERE 
            m.movieId IN ({movie_ids_str})
        """
        
        query_job = self.client.query(query)
        results = query_job.result()
        
        movies = []
        for row in results:
            movies.append({
                'movieId': row.movieId,
                'title': row.title,
                'genres': row.genres
            })
            
        return movies
    
    def get_tmdb_id(self, movie_id):
        """
        Get TMDB ID for a movie from the links table.
        """
        query = f"""
        SELECT 
            tmdbId
        FROM 
            `{self.project_id}.{self.dataset_id}.links`
        WHERE 
            movieId = {movie_id}
        """
        
        query_job = self.client.query(query)
        results = query_job.result()
        
        for row in results:
            return row.tmdbId
            
        return None

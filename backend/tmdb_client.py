import requests
import os
import logging

class TMDBClient:
    def __init__(self):
        self.api_key = os.environ.get('TMDB_API_KEY')
        self.base_url = 'https://api.themoviedb.org/3'
        self.poster_base_url = 'https://image.tmdb.org/t/p/w500'  # Using w500 size
        
        if not self.api_key:
            logging.warning("TMDB_API_KEY environment variable not set. Movie posters will not be available.")
    
    def get_movie_poster(self, tmdb_id):
        """
        Get the poster path for a movie from TMDB.
        
        Args:
            tmdb_id: TMDB ID of the movie
            
        Returns:
            Full URL to the movie poster, or None if not found
        """
        if not self.api_key:
            return None
            
        try:
            url = f"{self.base_url}/movie/{tmdb_id}"
            params = {
                'api_key': self.api_key
            }
            
            response = requests.get(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            poster_path = data.get('poster_path')
            
            if poster_path:
                return f"{self.poster_base_url}{poster_path}"
            else:
                return None
                
        except Exception as e:
            logging.error(f"Error getting movie poster: {e}")
            return None

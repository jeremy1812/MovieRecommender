from elasticsearch import Elasticsearch
import os
import logging

class ElasticsearchClient:
    def __init__(self):
        self.es_host = os.environ.get('ELASTICSEARCH_HOST', 'elasticsearch')
        self.es_port = int(os.environ.get('ELASTICSEARCH_PORT', 9200))
        self.index_name = os.environ.get('ELASTICSEARCH_INDEX', 'movies')
        
        # Connect to Elasticsearch
        self.client = Elasticsearch([f'http://{self.es_host}:{self.es_port}'])
        
        # Check if index exists, if not, create it
        if not self.client.indices.exists(index=self.index_name):
            self._create_index()
    
    def _create_index(self):
        """Create the Elasticsearch index with appropriate mappings"""
        mappings = {
            "mappings": {
                "properties": {
                    "movieId": {"type": "keyword"},
                    "title": {
                        "type": "text",
                        "analyzer": "english",
                        "fields": {
                            "keyword": {"type": "keyword"},
                            "completion": {
                                "type": "completion",
                                "analyzer": "standard"
                            }
                        }
                    },
                    "genres": {"type": "keyword"}
                }
            }
        }
        
        try:
            self.client.indices.create(index=self.index_name, body=mappings)
            logging.info(f"Created index {self.index_name}")
        except Exception as e:
            logging.error(f"Error creating index: {e}")
    
    def index_movies(self, movies):
        """
        Index movies in Elasticsearch.
        
        Args:
            movies: List of dictionaries with movieId, title, and genres
        """
        actions = []
        for movie in movies:
            action = {
                "_index": self.index_name,
                "_id": movie['movieId'],
                "_source": {
                    "movieId": movie['movieId'],
                    "title": movie['title'],
                    "genres": movie['genres'].split('|') if '|' in movie['genres'] else [movie['genres']],
                    "title_completion": movie['title']
                }
            }
            actions.append(action)
        
        from elasticsearch.helpers import bulk
        success, failed = bulk(self.client, actions, refresh=True)
        logging.info(f"Indexed {success} movies, {len(failed)} failed")
        
        return success, failed
    
    def search_movies(self, query, size=5):
        """
        Search for movies by title.
        
        Args:
            query: Search query
            size: Number of results to return
            
        Returns:
            List of movie dictionaries
        """
        # For autocomplete, use completion suggester
        body = {
            "suggest": {
                "movie-suggest": {
                    "prefix": query,
                    "completion": {
                        "field": "title.completion",
                        "size": size,
                        "skip_duplicates": True,
                        "fuzzy": {
                            "fuzziness": 1
                        }
                    }
                }
            },
            "query": {
                "multi_match": {
                    "query": query,
                    "fields": ["title^3", "genres"],
                    "fuzziness": "AUTO"
                }
            },
            "size": size
        }
        
        try:
            response = self.client.search(index=self.index_name, body=body)
            
            # Extract results from both the suggester and the query
            suggestions = []
            
            # Add suggester results
            if 'suggest' in response and 'movie-suggest' in response['suggest']:
                for suggestion in response['suggest']['movie-suggest'][0]['options']:
                    source = suggestion['_source']
                    suggestions.append({
                        'movieId': source['movieId'],
                        'title': source['title'],
                        'genres': source['genres']
                    })
            
            # Add query results that aren't already in suggestions
            if 'hits' in response and 'hits' in response['hits']:
                movie_ids = set(s['movieId'] for s in suggestions)
                for hit in response['hits']['hits']:
                    source = hit['_source']
                    if source['movieId'] not in movie_ids:
                        suggestions.append({
                            'movieId': source['movieId'],
                            'title': source['title'],
                            'genres': source['genres']
                        })
                        movie_ids.add(source['movieId'])
            
            # Limit to requested size
            return suggestions[:size]
            
        except Exception as e:
            logging.error(f"Error searching movies: {e}")
            return []

# Movie Recommendation Application

A web application that provides personalized movie recommendations based on user preferences.

## Architecture

This application consists of several components:

1. **Backend (Flask API)**
   - Handles movie search with Elasticsearch integration
   - Communicates with BigQuery to find similar users and get recommendations
   - Integrates with The Movie Database API for movie posters

2. **Frontend (Streamlit)**
   - Provides an interactive user interface
   - Allows users to search and select movies
   - Displays recommendations with movie posters

3. **Data Storage**
   - BigQuery for storing movie ratings and trained recommendation model
   - Elasticsearch for efficient movie search and autocomplete

## Similarity Computation Method

The application identifies similar users based on shared movie preferences using the following approach:

1. When a user selects movies they like, the system identifies users in the dataset who have rated those same movies highly (rating >= 4.0).
2. Users are ranked based on two factors:
   - The number of matching movies (more matches = higher similarity)
   - The match ratio (number of matches divided by total ratings, to handle users with many ratings)
3. The top similar users are then used to generate recommendations. The system finds movies that these similar users have rated highly but that the current user hasn't selected.
4. Recommendations are prioritized based on:
   - Number of similar users who liked the movie
   - Average rating from similar users

This approach effectively handles the cold start problem by finding users with similar taste profiles even without having the current user in the training data.

## Deployment

The application is deployed on Google Cloud using Cloud Run for both the backend and frontend containers. Elasticsearch is deployed as a separate service.

You can access the deployed application at: [Your Application URL]

## Local Development

To run the application locally:

1. Make sure you have Docker and Docker Compose installed
2. Create a credentials.json file with your Google Cloud service account key
3. Update the docker-compose.yml file with your Google Cloud project ID and TMDB API key
4. Run `docker-compose up --build`
5. Access the frontend at http://localhost:8501

## Data Sources

- Movie data is from the MovieLens Small dataset
- Movie posters are retrieved from The Movie Database API

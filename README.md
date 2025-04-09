# Movie Recommender Application

![image](https://github.com/user-attachments/assets/bf61e545-f052-4b80-b695-b57bda007e6b)

## Table of Contents
1. [Demo](#demo)
2. [Project Overview](#project-overview)
3. [System Architecture](#system-architecture)
4. [Technologies Used](#technologies-used)
5. [Key Features](#key-features)
6. [Deployment](#deployment)
7. [Local Deployment](#local-deployment)
8. [Data sources](#data-sources)
10. [Similarity Computation Method](#similarity-computation-method)
11. [Implementation Details](#implementation-details)
12. [Usage Guide](#usage-guide)
13. [Future Improvements](#future-improvements)

## Demo
You can test the live application at:
[https://movie-recommender-frontend-2pj5txkyka-ew.a.run.app/](https://movie-recommender-frontend-2pj5txkyka-ew.a.run.app/)

## Project Overview
This project is a movie recommendation system that allows users to search for movies, select their favorites, and get personalized recommendations based on their preferences. The system employs a two-tier architecture with separate frontend and backend services, both containerized and deployed on Google Cloud Run.

## System Architecture

### Frontend
- Built with Streamlit
- Provides an intuitive user interface for searching and interacting with movies
- Features an autocomplete search bar powered by Elasticsearch
- Displays movie information including titles, posters, genres, and ratings
- Allows users to add movies to their selection and request recommendations

### Backend
- RESTful API built with Python
- Handles recommendation logic using BigQuery ML
- Integrates with Elasticsearch for fast and accurate movie search functionality
- Processes user selections to generate personalized movie recommendations

## Technologies Used

- **Frontend**:
  - Streamlit
  - Streamlit-Searchbox
  - HTML/CSS

- **Backend**:
  - Python
  - Flask
  - BigQuery ML
  - Elasticsearch
  
- **Deployment**:
  - Docker
  - Google Cloud Run
  - Google Container Registry

## Key Features

1. **Smart Search with Autocomplete**: Powered by Elasticsearch for lightning-fast movie search with autocomplete functionality
2. **Visual Movie Discovery**: Browse through popular movies with posters and ratings
3. **Personalized Recommendations**: Get movie recommendations based on your selected favorites
4. **Detailed Movie Information**: View comprehensive details about each movie including ratings, genres, and posters
5. **User-Friendly Interface**: Clean and intuitive design for seamless user experience

## Deployment

The application is deployed on Google Cloud using Cloud Run for both the backend and frontend containers. Elasticsearch is deployed as a separate service.

You can access the deployed application at: [https://movie-recommender-frontend-2pj5txkyka-ew.a.run.app/](https://movie-recommender-frontend-2pj5txkyka-ew.a.run.app/)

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

## Similarity Computation Method

The recommendation system uses a Matrix Factorization model implemented with BigQuery ML to identify similar users and recommend movies based on collaborative filtering. Here's how it works:

1. **Matrix Factorization**: The system uses a collaborative filtering approach based on matrix factorization, which decomposes the user-movie interaction matrix into lower-dimensional user factors and movie factors.

2. **User Similarity**: When a user selects movies, the system identifies users with similar preferences by comparing the latent factors in the model. The similarity between users is calculated using cosine similarity in the latent factor space.

3. **Cold Start Solution**: For new users who haven't rated movies yet, the system can generate recommendations based on the movies they select during their session. This is achieved by inferring their preferences from these selections and finding users with similar taste patterns.

4. **Rating Prediction**: The model predicts how a user would rate movies they haven't seen yet by multiplying the user's latent factors with movie latent factors.

5. **Recommendation Generation**: Movies are ranked based on their predicted ratings, and the top-ranked movies that the user hasn't already selected are recommended.

The model provides personalized recommendations that improve as users select more movies, creating a more refined preference profile.

This approach effectively handles the cold start problem by finding users with similar taste profiles even without having the current user in the training data.

## Implementation Details

### Frontend Implementation
The frontend is built with Streamlit, featuring:
- Responsive interface with movie posters and details
- Autocomplete search functionality for quick movie discovery
- Selected movies tracking in the sidebar
- Recommendation display with easy navigation
- Detailed movie information display

### Backend Implementation
The backend leverages:
- BigQuery ML for model training and inference
- Elasticsearch for efficient movie search and autocomplete
- RESTful API endpoints for frontend communication
- Efficient caching mechanisms for improved performance

### API Endpoints
- `/search`: Search for movies with optional filtering
- `/autocomplete`: Provide movie suggestions as the user types
- `/cold_recommend`: Generate recommendations based on selected movies
- `/movie_details`: Retrieve detailed information about a specific movie

## Usage Guide

1. **Search for Movies**:
   - Use the search bar to find movies by title
   - Select from the autocomplete suggestions
   - Browse the popular movies section
   - Only do the autocomplete when there is more than 2 letters written

  ![image](https://github.com/user-attachments/assets/ac3319de-81d6-4137-88a9-d9f5ad713123)

2. **View Movie Details**:
   - Click on "Details" to see comprehensive information about a movie (If it doesn't work click a second time to display the details on top of the page)
   - Check ratings, genres, trailer and other metadata

![image](https://github.com/user-attachments/assets/3636a028-545a-4de5-9b4c-1f78e739e6d8)

3. **Get Personalized Recommendations**:
   - Add movies to your selection by clicking "Add"
   - Selected movies appear in the sidebar
   - Click "Get Recommendations" to receive personalized suggestions

![image](https://github.com/user-attachments/assets/ea42d69a-1d08-4ab3-924c-313e7453e1ab)

4. **Manage Your Selection**:
   - Remove individual movies by clicking the "✕" button
   - Use "Remove All Above" to clear your selection

![image](https://github.com/user-attachments/assets/d47e0724-bccd-4fb6-9039-b751a4e6765e)

## Future Improvements

Potential enhancements for future versions:
- User accounts for persistent preferences
- Advanced filtering options by genre, year, and rating
- Integration with external APIs for additional movie data
- Social features to share recommendations
- Mobile-optimized interface
- More accurate recommandation model

---

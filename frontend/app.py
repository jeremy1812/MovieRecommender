# Import necessary libraries
import streamlit as st
import requests
import os
import base64
import json
from urllib.parse import unquote
from streamlit_searchbox import st_searchbox
import time
import re

# Configuration
API_URL = os.getenv("BACKEND_URL", "http://backend:8080")
st.set_page_config(page_title="Movie Recommender", page_icon="🎬", layout="wide")

# Initialize session state variables if they don't exist
if 'selected_movies' not in st.session_state:
    st.session_state.selected_movies = []
if 'recommendations' not in st.session_state:
    st.session_state.recommendations = []
if 'movie_details' not in st.session_state:
    st.session_state.movie_details = None
if 'search_results' not in st.session_state:
    st.session_state.search_results = []
if 'search_query' not in st.session_state:
    st.session_state.search_query = ""
if 'displayed_movie' not in st.session_state:
    st.session_state.displayed_movie = None

# Process URL parameters for movie selection
if 'add_movie' in st.query_params and st.query_params['add_movie'][0] == 'true':
    try:
        # Get individual parameters
        movie_id = st.query_params.get('movie_id', [''])[0]
        title = st.query_params.get('movie_title', [''])[0]
        genres = st.query_params.get('movie_genres', [''])[0]
        
        # Log received data
        print(f"Received movie data: id={movie_id}, title={title}, genres={genres}")
        
        # Check if movie is not already in selection
        if not any(str(m.get('movieId', '')) == str(movie_id) for m in st.session_state.selected_movies):
            # Add movie to selection
            st.session_state.selected_movies.append({
                'movieId': movie_id,
                'title': title,
                'genres': genres
            })
            st.success(f"Added '{title}' to your selection")
        
        # Clear URL parameters to prevent reprocessing
        st.query_params.clear()
        
        # Version-compatible rerun
        try:
            st.rerun()
        except AttributeError:
            st.experimental_rerun()
    except Exception as e:
        st.error(f"Error processing movie data: {str(e)}")
        print(f"Error processing movie data: {e}")
        st.query_params.clear()

# Handle movie display from URL parameters
# This is for displaying a movie directly from the URL (e.g., from a search result)
elif 'display_movie' in st.query_params and st.query_params['display_movie'][0] == 'true':
    try:
        # Get individual parameters
        movie_id = st.query_params.get('movie_id', [''])[0]
        title = st.query_params.get('movie_title', [''])[0]
        genres = st.query_params.get('movie_genres', [''])[0]
        poster_path = st.query_params.get('poster_path', [''])[0]
        tmdb_rating = st.query_params.get('tmdb_rating', ['0'])[0]
        tmdb_id = st.query_params.get('tmdb_id', [''])[0]
        
        # Create a movie object to display
        movie_to_display = {
            'movieId': movie_id,
            'title': title,
            'genres': genres,
            'poster_path': poster_path,
            'tmdb_rating': float(tmdb_rating) if tmdb_rating else 0,
            'tmdbId': tmdb_id
        }
        
        # Store in session state for display WITHOUT clearing existing results
        st.session_state.displayed_movie = movie_to_display
        st.session_state.search_query = title
        
        # Clear URL parameters to prevent reprocessing
        st.query_params.clear()
        
        # Version-compatible rerun
        try:
            st.rerun()
        except AttributeError:
            st.experimental_rerun()
    except Exception as e:
        st.error(f"Error processing movie display: {str(e)}")
        print(f"Error processing movie display: {e}")
        st.query_params.clear()

# Legacy parameter handling (for backward compatibility)
elif 'movie_id' in st.query_params:
    # Extract parameters from URL
    movie_id = st.query_params['movie_id'][0]
    title = st.query_params.get('title', [''])[0]
    genres = st.query_params.get('genres', [''])[0]
    
    # Debug logging to see what's coming in from URL
    print(f"URL parameters received: movie_id={movie_id}, title={title}, genres={genres}")
    
    # Check if the movie is not already in the selection (use string comparison for safety)
    if not any(str(m.get('movieId', '')) == str(movie_id) for m in st.session_state.selected_movies):
        # Add the movie to the selection
        new_movie = {
            'movieId': movie_id,
            'title': title,
            'genres': genres
        }
        
        # Debug what we're adding
        print(f"Adding movie to selection: {new_movie}")
        
        st.session_state.selected_movies.append(new_movie)
        st.success(f"Added '{title}' to your selection")
    
    # Clear URL parameters and rerun
    st.query_params.clear()
    # Version-compatible rerun
    try:
        st.rerun()
    except AttributeError:
        st.experimental_rerun()

# Utility functions
def get_poster_url(movie):
    """Get the movie poster URL or a placeholder if none exists"""
    poster_path = movie.get('poster_path')
    if poster_path:
        return poster_path
    return "https://via.placeholder.com/300x450?text=No+Poster"

# Format rating as a number out of 10
def format_rating(rating):
    """Format rating as a number out of 10"""
    if rating is None or rating == 0:
        return "No rating"
    return f"{rating:.1f}/10"

# Add a movie to the selection list
def add_to_selection(movie):
    """Add a movie to the list of selected movies"""
    if not any(str(m.get('movieId', '')) == str(movie.get('movieId', '')) for m in st.session_state.selected_movies):
        st.session_state.selected_movies.append(movie)
        st.success(f"Added '{movie['title']}' to your selection")
        # Version-compatible rerun
        try:
            st.rerun()
        except AttributeError:
            st.experimental_rerun()

# Remove a movie from the selection list
def remove_from_selection(movie_id):
    """Remove a movie from the list of selected movies"""
    st.session_state.selected_movies = [m for m in st.session_state.selected_movies if str(m.get('movieId', '')) != str(movie_id)]
    # Version-compatible rerun
    try:
        st.rerun()
    except AttributeError:
        st.experimental_rerun()

# Search for movies using the backend API
def search_movies(query=""):
    """Search for movies using the backend API"""
    try:
        params = {"query": query, "min_rating": 4} if query else {"min_rating": 4}
        response = requests.get(f"{API_URL}/search", params=params)
        
        if response.status_code == 200:
            results = response.json()
            # Filtrer pour exclure les films sans poster et avec rating < 4
            filtered_results = [
                movie for movie in results 
                if movie.get('poster_path') is not None
                and float(movie.get('tmdb_rating', 0)) >= 4.0
            ]
            st.session_state.search_results = filtered_results
            return filtered_results
        return []
    except Exception as e:
        st.error(f"Error searching movies: {str(e)}")
        return []

# Get recommendations based on selected movies
def get_recommendations():
    """Get recommendations based on selected movies"""
    if not st.session_state.selected_movies:
        st.error("Please select at least one movie first")
        return
    
    try:
        selected_movie_ids = [movie.get('movieId', '') for movie in st.session_state.selected_movies]
        response = requests.post(
            f"{API_URL}/cold_recommend",
            json={"selected_movies": selected_movie_ids}
        )
        
        if response.status_code == 200:
            st.session_state.recommendations = response.json()
            st.success("Here are your personalized recommendations!")
            # Version-compatible rerun
            try:
                st.rerun()
            except AttributeError:
                st.experimental_rerun()
        else:
            st.error(f"Error getting recommendations: {response.status_code}")
    except Exception as e:
        st.error(f"Error: {str(e)}")

# Display a grid of movies with details and add buttons
def display_movie_grid(movies, title, add_button=True):
    """Display a grid of movies"""
    st.subheader(title)
    
    if not movies:
        st.info("No movies to display")
        return
    
    # Filtrer pour exclure les films sans poster et avec rating < 4
    filtered_movies = [
        movie for movie in movies 
        if movie.get('poster_path') is not None
        and float(movie.get('tmdb_rating', 0)) >= 4.0
    ]
    
    if not filtered_movies:
        st.info("No movies with ratings above 4 and valid posters available")
        return
    
    # Display in a grid
    cols = st.columns(4)
    
    for i, movie in enumerate(filtered_movies):
        with cols[i % 4]:
            poster_url = get_poster_url(movie)
            st.image(poster_url, use_container_width=True)
            
            st.markdown(f"**{movie.get('title', 'Unknown')}**")
            
            tmdb_rating = movie.get('tmdb_rating', 0)
            st.markdown(f"Rating: {format_rating(tmdb_rating)}")
            
            genres = movie.get('genres', '')
            if isinstance(genres, list):
                genres = ", ".join(genres)
            st.markdown(f"Genres: {genres}")
            
            # Action buttons
            col1, col2 = st.columns(2)
            with col1:
                # Add code for Details button here
                if st.button("Details", key=f"details_{movie.get('movieId', '')}_{i}"):
                    # Here you can fetch and display movie details
                    tmdb_id = movie.get('tmdbId')
                    if tmdb_id:
                        try:
                            response = requests.get(f"{API_URL}/movie_details?tmdbId={tmdb_id}")
                            if response.status_code == 200:
                                st.session_state.movie_details = response.json()
                                # You can also display the details here if needed
                        except Exception as e:
                            st.error(f"Error fetching movie details: {str(e)}")
            
            with col2:
                if add_button:
                    movie_id = movie.get('movieId', '')
                    # Check if the movie is already in the selection
                    if any(str(m.get('movieId', '')) == str(movie_id) for m in st.session_state.selected_movies):
                        st.button("Added ✓", key=f"add_{movie_id}_{i}", disabled=True)
                    else:
                        if st.button("Add", key=f"add_{movie_id}_{i}"):
                            add_to_selection(movie)

# Function to strip HTML tags from text
def strip_html_tags(text):
    """Remove HTML tags like <strong> from Elasticsearch highlight."""
    return re.sub('<[^<]+?>', '', text)

# Function to search for movies with autocomplete
def search_movies_autocomplete(query: str):
    """Call backend /autocomplete and return suggestion list with tuples for display."""
    if not query or len(query) < 2:
        return []

    try:
        response = requests.get(f"{API_URL}/autocomplete", params={"query": query})
        if response.status_code == 200:
            suggestions = response.json()
            results = []

            for movie in suggestions:
                # Extract movie details
                movie_id = movie.get('movieId', '')
                title = movie.get('title', "Unknown Title")
                year = ""
                
                # Extract year from title if available formatted as "Title (YYYY)"
                match = re.search(r'\((\d{4})\)$', title)
                if match:
                    year = match.group(1)
                
                # Create a tuple for the display
                # The first element of the tuple is what will be displayed in the search box
                display_text = f"{title}"
                
                # The second element is the movie object itself
                # You can store any additional information you need in the movie object
                movie_data = {
                    "movieId": movie_id,
                    "title": title,
                    "genres": movie.get('genres', ''),
                    "tmdbId": movie.get('tmdbId'),
                    "poster_path": movie.get('poster_path'),
                    "tmdb_rating": movie.get('tmdb_rating', 0)
                }
                
                # Add the tuple to the results list
                results.append((display_text, movie_data))

            return results

    except Exception as e:
        st.error(f"Autocomplete error: {e}")
        return []
    
def main():
    st.title("📽️Searching for a Movie ? Get our best recommandations !🍿")
    
    # Streamlit native autocomplete
    st.markdown("### 🔍 Search for a movie")

    selected_option = st_searchbox(
        search_movies_autocomplete,
        placeholder="Type a movie title...",
        label="",
        key="smart_searchbox",
        clear_on_submit=True,
        debounce=300
    )

    # If a movie is selected, process it
    if selected_option:
        # Journalise the selected option for debugging
        print(f"Selected option type: {type(selected_option)}")
        print(f"Selected option content: {selected_option}")
        
        # Check every format for the selected option
        if isinstance(selected_option, dict) and "movieId" in selected_option:
            # Direct format: { "movieId": movie_id, "title": "Movie Title", ... }
            movie = selected_option
        elif isinstance(selected_option, dict) and "value" in selected_option:
            # st_searchbox format: { "value": movie_data, "label": "Movie Title" }
            movie = selected_option["value"]
        elif isinstance(selected_option, tuple) and len(selected_option) == 2:
            # Tuple format: (label, movie_data)
            movie = selected_option[1]
        elif isinstance(selected_option, str):
            # String format with ID and title (if you have used this approach)
            try:
                movie_id = selected_option.split("::")[0]
                movie = st.session_state.movie_suggestions.get(movie_id)
            except:
                movie = None
        else:
            # Attempt to decode a JSON string if it's not a dict or tuple
            try:
                # If it's a serialized JSON string, decode it
                movie = {
                    "movieId": getattr(selected_option, "movieId", None) or selected_option.get("movieId", ""),
                    "title": getattr(selected_option, "title", None) or selected_option.get("title", "Unknown"),
                    "genres": getattr(selected_option, "genres", None) or selected_option.get("genres", ""),
                    "tmdbId": getattr(selected_option, "tmdbId", None) or selected_option.get("tmdbId", None),
                    "poster_path": getattr(selected_option, "poster_path", None) or selected_option.get("poster_path", None),
                    "tmdb_rating": getattr(selected_option, "tmdb_rating", None) or selected_option.get("tmdb_rating", 0)
                }
            except:
                st.warning("Format de résultat de recherche inattendu. Veuillez réessayer.")
                st.write("Info de débogage:", selected_option)
                movie = None
    
        
        if movie:
            # Display the selected movie in the main area
            poster_col, info_col = st.columns([1, 3])
            
            with poster_col:
                # Display the movie poster if available
                poster_path = movie.get('poster_path')
                if poster_path:
                    st.image(poster_path, width=150)
                else:
                    st.image("https://via.placeholder.com/150x225?text=No+Poster")
            
            with info_col:
                title = movie.get("title", "Unknown Title")
                genres = movie.get("genres", "Unknown")
                
                st.write(f"**Selected:** {title}")
                st.markdown(f"*Genres:* {genres}")

            col1, col2 = st.columns(2)
            with col1:
                if st.button("Details", key=f"details_{movie.get('movieId', 'unknown')}"):
                    # Be sure the movie has a tmdbId before fetching details
                    tmdb_id = movie.get('tmdbId')
                    if tmdb_id:
                        try:
                            response = requests.get(f"{API_URL}/movie_details?tmdbId={tmdb_id}")
                            if response.status_code == 200:
                                st.session_state.movie_details = response.json()
                        except Exception as e:
                            st.error(f"Error fetching movie details: {str(e)}")
                    # Store the displayed movie in session state
                    st.session_state.displayed_movie = movie
                    try: 
                        st.rerun()
                    except AttributeError:
                        st.experimental_rerun()

            with col2:
                if not any(str(m.get('movieId', '')) == str(movie.get('movieId', '')) for m in st.session_state.selected_movies):
                    if st.button("Add", key=f"add_{movie.get('movieId', 'unknown')}"):
                        st.session_state.selected_movies.append(movie)
                        st.success(f"Added '{movie['title']}' to your selection")
                        try : 
                            st.rerun()
                        except AttributeError:
                            st.experimental_rerun()
                else:
                    st.button("Added ✓", key=f"added_{movie.get('movieId', 'unknown')}", disabled=True)

    # Sidebar for selected movies
    with st.sidebar:
        st.header("Your Selected Movies")
        if not st.session_state.selected_movies:
            st.info("No movies selected yet. Use the search or browse popular movies below.")
        else:
            # Display selected movies with remove buttons 
            for i, movie in enumerate(st.session_state.selected_movies):
                col1, col2 = st.columns([4, 1])  # 80% pour le titre, 20% pour la croix
                with col1:
                    st.markdown(f"**{i+1}. {movie.get('title')}**")
                with col2:
                    if st.button("✕", key=f"remove_{movie.get('movieId')}", help="Remove this movie"):
                        remove_from_selection(movie.get('movieId'))
            
            # Recommendations button
            if len(st.session_state.selected_movies) > 0:
                if st.button("Get Recommendations"):
                    get_recommendations()
                
                # Button to remove all selected movies
                if st.button("Remove All Above"):
                    st.session_state.selected_movies = []
                    try:
                        st.rerun()
                    except AttributeError:
                        st.experimental_rerun()
    
    # Display the search results if available
    if st.session_state.displayed_movie:
        st.subheader(f"You searched for: {st.session_state.displayed_movie.get('title')}")
        
        # Display the movie poster and details
        col1, col2 = st.columns([1, 2])
        
        with col1:
            poster_url = get_poster_url(st.session_state.displayed_movie)
            st.image(poster_url, use_container_width=True)
        
        with col2:
            st.markdown(f"## {st.session_state.displayed_movie.get('title')}")
            
            tmdb_rating = st.session_state.displayed_movie.get('tmdb_rating', 0)
            st.markdown(f"**Rating:** {format_rating(tmdb_rating)}")
            
            genres = st.session_state.displayed_movie.get('genres', '')
            if isinstance(genres, list):
                genres = ", ".join(genres)
            st.markdown(f"**Genres:** {genres}")
            
            # Action buttons
            col_details, col_add = st.columns(2)
            
            with col_details:
                if st.button("Details", key="detail_search_result"):
                    tmdb_id = st.session_state.displayed_movie.get('tmdbId')
                    if tmdb_id:
                        try:
                            response = requests.get(f"{API_URL}/movie_details?tmdbId={tmdb_id}")
                            if response.status_code == 200:
                                st.session_state.movie_details = response.json()
                        except Exception as e:
                            st.error(f"Error fetching movie details: {str(e)}")
            
            with col_add:
                # Check if the movie is already in the selection
                movie_id = st.session_state.displayed_movie.get('movieId', '')
                if any(str(m.get('movieId', '')) == str(movie_id) for m in st.session_state.selected_movies):
                    st.button("Added ✓", key="add_search_result", disabled=True)
                else:
                    if st.button("Add", key="add_search_result"):
                        add_to_selection(st.session_state.displayed_movie)
        
        # Add a button to clear the search
        if st.button("Clear search", key="clear_search"):
            st.session_state.displayed_movie = None
            try:
                st.rerun()
            except AttributeError:
                st.experimental_rerun()
        
        st.markdown("---")  # Séparateur

    # Display recommendations if available
    if st.session_state.recommendations:
        display_movie_grid(
            st.session_state.recommendations, 
            "Your Personalized Recommendations", 
            add_button=True
        )
    
    # Display popular movies if no search result is displayed
    movies = search_movies()
    display_movie_grid(movies, "Popular and Trending Movies 🌟")

# Execute the application
if __name__ == "__main__":
    # Check if there are movie details to display
    if st.session_state.movie_details:
        details = st.session_state.movie_details
        
        with st.expander("Movie Details", expanded=True):
            cols = st.columns([1, 2])
            
            with cols[0]:
                if details.get('poster_path'):
                    st.image(details['poster_path'], use_container_width=True)
            
            with cols[1]:
                st.markdown(f"## {details.get('title', 'Unknown')}")
                
                if details.get('release_date'):
                    st.markdown(f"**Release Date:** {details['release_date']}")
                
                if details.get('vote_average'):
                    st.markdown(f"**Rating:** {details['vote_average']}/10 ({details.get('vote_count', 0)} votes)")
                
                if details.get('genres'):
                    genres_str = ", ".join(details['genres'])
                    st.markdown(f"**Genres:** {genres_str}")
                
                if details.get('runtime'):
                    st.markdown(f"**Runtime:** {details['runtime']} minutes")
                
                if details.get('directors'):
                    directors = ", ".join([d.get('name', '') for d in details['directors']])
                    st.markdown(f"**Director(s):** {directors}")
            
            if details.get('overview'):
                st.markdown("### Overview")
                st.write(details['overview'])
            
            if details.get('cast'):
                st.markdown("### Cast")
                cast_str = ", ".join([f"{c.get('name', '')} as {c.get('character', '')}" for c in details['cast']])
                st.write(cast_str)
            
            if details.get('trailer'):
                st.markdown("### Trailer")
                st.markdown(f"[Watch Trailer]({details['trailer']})")
            
            # Button to close details
            if st.button("Close Details"):
                st.session_state.movie_details = None
                try:
                    st.rerun()
                except AttributeError:
                    st.experimental_rerun()
    
    main()

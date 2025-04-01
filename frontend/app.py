import streamlit as st
import requests

BACKEND_URL = "https://37fc985c4575423e8723392db94d8876.europe-west3.gcp.cloud.es.io:443"  # Remplacez par l'URL de votre backend déployé sur Cloud Run

st.title("Movie Recommender")

liked_movies = st.text_input("Entrez les IDs des films que vous aimez (séparés par des virgules)")

if st.button("Obtenir des recommandations"):
    # Convertir la saisie en liste d'entiers
    liked_list = [int(id.strip()) for id in liked_movies.split(',') if id.strip().isdigit()]
    
    # Appel de l'API backend
    response = requests.post(f"{BACKEND_URL}/recommend-coldstart", json={"liked_movies": liked_list})
    
    if response.status_code == 200:
        data = response.json()
        st.subheader("Films Recommandés")
        for rec in data['recommendations']:
            st.write(f"{rec['title']} (Score moyen: {rec['score']:.2f})")
    else:
        st.error("Erreur lors de la récupération des recommandations.")

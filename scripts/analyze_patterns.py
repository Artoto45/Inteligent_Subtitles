import pandas as pd
import sys
import os
import logging
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
import nltk
from nltk.corpus import stopwords
import re

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("PatternDiscovery")

# Download stopwords if needed
try:
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('stopwords')

def normalize_text(text):
    if not isinstance(text, str):
        return ""
    # Lowercase, remove special chars
    text = text.lower()
    text = re.sub(r'[^a-záéíóúñ\s]', '', text)
    return text.strip()

def analyze_patterns():
    logger.info("Starting Pattern Discovery...")
    
    # 1. Load Data
    import sqlite3
    db_path = "intel_subs.db"
    texts = []
    
    if os.path.exists(db_path):
        try:
            conn = sqlite3.connect(db_path)
            # Fetch client transcripts where NO suggestion was provided (unhandled)
            query = """
                SELECT text FROM transcripts 
                WHERE speaker = 'client' 
                AND (suggestion_id IS NULL OR suggestion_id = '')
                AND length(text) > 5
            """
            df_db = pd.read_sql_query(query, conn)
            conn.close()
            
            if not df_db.empty:
                logger.info(f"Loaded {len(df_db)} unhandled transcripts from DB.")
                texts = df_db["text"].tolist()
            else:
                logger.warning("DB exists but found no unhandled transcripts.")
        except Exception as e:
            logger.error(f"Error reading DB: {e}")
    else:
        logger.warning(f"Database {db_path} not found.")

    if not texts:
        logger.info("Using MOCK data for demonstration.")
        texts = [
            "hola buenos días quería saber el precio",
            "cuánto cuesta el servicio",
            "me parece muy caro no gracias",
            "el precio es muy alto",
            "no tengo dinero ahora",
            "tengo que hablar con mi esposa",
            "lo consultaré con mi marido",
            "no me interesa por el momento",
            "ya tengo otro proveedor",
            "estoy ocupado llámame luego",
            "ahora no puedo atenderte estoy trabajando",
            "llámame mañana por la tarde",
            "no me interesa gracias",
            "es demsiado costoso para mi",
            "no puedo pagarlo ahora"
        ] * 5
    
    df = pd.DataFrame(texts, columns=["text"])
    
    # Preprocess
    spanish_stop_words = stopwords.words('spanish')
    # Add custom stopwords
    custom_stops = ['hola', 'buenos', 'dias', 'gracias', 'adios']
    spanish_stop_words.extend(custom_stops)
    
    # Vectorize
    vectorizer = TfidfVectorizer(
        max_df=0.8, 
        min_df=2, 
        stop_words=spanish_stop_words,
        max_features=1000
    )
    
    try:
        tfidf_matrix = vectorizer.fit_transform(df["text"])
    except ValueError:
        logger.warning("Not enough data to discover patterns.")
        return

    # Clustering (K-Means)
    num_clusters = 3 # Small number for this test
    kmeans = KMeans(n_clusters=num_clusters, random_state=42)
    kmeans.fit(tfidf_matrix)
    
    df["cluster"] = kmeans.labels_
    
    logger.info("Analysis Complete. Top Patterns Found:")
    print("-" * 60)
    
    terms = vectorizer.get_feature_names_out()
    order_centroids = kmeans.cluster_centers_.argsort()[:, ::-1]
    
    for i in range(num_clusters):
        print(f"Cluster {i}:")
        
        # Top keywords
        top_terms = [terms[ind] for ind in order_centroids[i, :3]]
        print(f"  Keywords: {', '.join(top_terms)}")
        
        # Sample phrases
        samples = df[df["cluster"] == i]["text"].sample(min(3, len(df))).values
        print(f"  Samples: {samples}")
        print("-" * 60)

if __name__ == "__main__":
    analyze_patterns()

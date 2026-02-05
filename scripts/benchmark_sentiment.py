import time
import sys
import logging

try:
    from textblob import TextBlob
except ImportError:
    print("TextBlob not installed.")

try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
except ImportError:
    print("vaderSentiment not installed.")

try:
    from transformers import pipeline
except ImportError:
    print("transformers not installed.")

SAMPLE_TEXTS = [
    "Me encanta este producto, es maravilloso y funciona perfecto.",
    "Odio el servicio, es terrible y nunca me atienden bien.",
    "El precio es normal, ni caro ni barato, pero podría mejorar.",
    "No estoy seguro si quiero comprarlo ahora mismo, llámame luego.",
    "¡Es una estafa total! Quiero mi dinero de vuelta inmediatamente."
]

def benchmark_sentiment():
    print(f"Iniciando Benchmark de Sentimiento...")
    print("-" * 80)
    print(f"{'Modelo':<15} | {'Load Time':<10} | {'Avg Latency':<12} | {'Accuracy Check'}")
    print("-" * 80)

    # 1. TextBlob (Baseline)
    try:
        start_load = time.time()
        # Warmup
        TextBlob("test")
        load_time = time.time() - start_load
        
        times = []
        for text in SAMPLE_TEXTS:
            start = time.time()
            blob = TextBlob(text)
            _ = blob.sentiment.polarity
            times.append(time.time() - start)
        
        avg_time = sum(times) / len(times) * 1000 # ms
        print(f"{'TextBlob':<15} | {load_time:<10.4f} | {avg_time:<12.2f}ms | Base (Pol: {TextBlob(SAMPLE_TEXTS[0]).sentiment.polarity:.2f})")
    except Exception as e:
        print(f"TextBlob Failed: {e}")

    # 2. VADER
    try:
        start_load = time.time()
        analyzer = SentimentIntensityAnalyzer()
        load_time = time.time() - start_load
        
        times = []
        for text in SAMPLE_TEXTS:
            start = time.time()
            _ = analyzer.polarity_scores(text)
            times.append(time.time() - start)
        
        avg_time = sum(times) / len(times) * 1000 # ms
        score = analyzer.polarity_scores(SAMPLE_TEXTS[0])['compound']
        print(f"{'VADER':<15} | {load_time:<10.4f} | {avg_time:<12.2f}ms | Score: {score:.2f}")
    except Exception as e:
        print(f"VADER Failed: {e}")

    # 3. DistilBERT (Multilingual)
    try:
        print("Cargando DistilBERT (puede tardar)...")
        start_load = time.time()
        # Usamos un modelo pequeño multilingüe para sentimiento
        sentiment_pipeline = pipeline("sentiment-analysis", model="lxyuan/distilbert-base-multilingual-cased-sentiments-student")
        load_time = time.time() - start_load
        
        times = []
        for text in SAMPLE_TEXTS:
            start = time.time()
            _ = sentiment_pipeline(text)
            times.append(time.time() - start)
        
        avg_time = sum(times) / len(times) * 1000 # ms
        res = sentiment_pipeline(SAMPLE_TEXTS[0])[0]
        print(f"{'DistilBERT':<15} | {load_time:<10.4f} | {avg_time:<12.2f}ms | {res['label']} ({res['score']:.2f})")
    except Exception as e:
        print(f"DistilBERT Failed: {e}")

    print("-" * 80)

if __name__ == "__main__":
    benchmark_sentiment()

# Agent Profile Analysis Script
# Extracts personalized insights from agent speech patterns

import sqlite3
from collections import Counter

# Centralized DB path from main database module
import database

def analyze_agent_profile():
    conn = sqlite3.connect(database.get_db_file())
    c = conn.cursor()
    
    # 1. Get all agent text
    c.execute("SELECT text FROM transcripts WHERE speaker='agent' AND text IS NOT NULL")
    all_text = " ".join([r[0].lower() for r in c.fetchall()])
    
    # 2. Word frequency
    stopwords = {'this', 'that', 'with', 'have', 'just', 'your', 'from', 'will', 
                 'they', 'what', 'when', 'about', 'there', 'would', 'their', 'been',
                 'were', 'some', 'them', 'into', 'more', 'could', 'than', 'other',
                 'which', 'time', 'very', 'year', 'said', 'each', 'also', 'made',
                 'came', 'come', 'make', 'like', 'back', 'only', 'over', 'such',
                 'after', 'most', 'then', 'well', 'much', 'does', 'before', 'here',
                 'must', 'being', 'both', 'between', 'under', 'never', 'every',
                 'where', 'while', 'might', 'shall', 'okay', 'yeah', 'going'}
    
    words = [w for w in all_text.split() if len(w) > 3 and w not in stopwords]
    word_freq = Counter(words).most_common(20)
    
    print("=" * 60)
    print("🧠 PERFIL DEL AGENTE (Lo que el sistema aprendió de ti)")
    print("=" * 60)
    
    # 3. Total stats
    c.execute("SELECT COUNT(*) FROM transcripts WHERE speaker='agent'")
    total_phrases = c.fetchone()[0]
    print(f"\n📊 Total de frases tuyas analizadas: {total_phrases}")
    
    # 4. Word cloud
    print("\n🔤 Tu Vocabulario Más Frecuente:")
    for i, (word, count) in enumerate(word_freq[:15], 1):
        bar = "█" * min(count // 5, 20)
        print(f"   {i:2}. {word:15} {bar} ({count}×)")
    
    # 5. Phrase patterns
    c.execute("SELECT text FROM transcripts WHERE speaker='agent' AND LENGTH(text) > 30 LIMIT 100")
    phrases = [r[0] for r in c.fetchall()]
    
    # Opening patterns
    openers = [p for p in phrases if any(p.lower().startswith(x) for x in ['hi ', 'hello', 'good morning', 'good afternoon'])]
    print(f"\n👋 Aperturas típicas: {len(openers)} detectadas")
    if openers:
        print(f'   Ejemplo: "{openers[0][:60]}..."')
    
    # Questions
    questions = [p for p in phrases if '?' in p]
    print(f"\n❓ Preguntas que haces: {len(questions)} detectadas")
    if questions:
        print(f'   Ejemplo: "{questions[0][:60]}..."')
    
    # Closing patterns
    closers = [p for p in phrases if any(x in p.lower() for x in ['bye', 'thank you', 'have a good'])]
    print(f"\n👋 Cierres típicos: {len(closers)} detectados")
    if closers:
        print(f'   Ejemplo: "{closers[0][:60]}..."')
    
    # 6. Sentiment of your calls
    c.execute("""
        SELECT sentiment, COUNT(*) FROM transcripts 
        WHERE speaker='agent' AND sentiment IS NOT NULL 
        GROUP BY sentiment
    """)
    sentiments = dict(c.fetchall())
    print("\n😊 Tono de tus mensajes:")
    for sent, count in sentiments.items():
        print(f"   {sent}: {count}")
    
    # 7. Average phrase length
    c.execute("SELECT AVG(LENGTH(text)) FROM transcripts WHERE speaker='agent'")
    avg_len = c.fetchone()[0] or 0
    print(f"\n📏 Longitud promedio de frase: {avg_len:.0f} caracteres")
    
    conn.close()
    print("\n" + "=" * 60)

if __name__ == "__main__":
    analyze_agent_profile()

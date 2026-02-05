import pandas as pd
import pickle
import os
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score, confusion_matrix

def train_model(data_path='training_data.csv', model_dir='models'):
    print("🚀 Starting Model Training...")
    
    # 1. Load Data
    if not os.path.exists(data_path):
        print(f"❌ Data file not found: {data_path}")
        return
        
    df = pd.read_csv(data_path)
    
    # Basic cleaning
    df = df.dropna(subset=['text'])
    X = df['text']
    y = df['label']
    
    print(f"📊 Dataset Size: {len(df)} samples")
    print(f"   Distribution: {y.value_counts().to_dict()}")
    
    # 2. Split Data (80/20)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    
    # 3. Vectorization (TF-IDF)
    # n-grams (1,2) to capture "not interested" vs "interested"
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=1000)
    X_train_vec = vectorizer.fit_transform(X_train)
    X_test_vec = vectorizer.transform(X_test)
    
    # 4. Train Model (Logistic Regression)
    # Class weight balanced because transfers are rare events
    model = LogisticRegression(class_weight='balanced', solver='liblinear')
    model.fit(X_train_vec, y_train)
    
    # 5. Evaluation
    y_pred = model.predict(X_test_vec)
    print("\n📈 Evaluation Results:")
    print(f"   Accuracy: {accuracy_score(y_test, y_pred):.2f}")
    print("\n   Report:")
    print(classification_report(y_test, y_pred))
    
    # 6. Feature Importance (Interpretability)
    feature_names = vectorizer.get_feature_names_out()
    coefs = model.coef_[0]
    # Top 10 Positive (Transfer Indicators)
    top10_pos = sorted(zip(coefs, feature_names), reverse=True)[:10]
    # Top 10 Negative (NI Indicators)
    top10_neg = sorted(zip(coefs, feature_names))[:10]
    
    print("\n🔍 Top Predictors for TRANSFER (+):")
    for coef, feat in top10_pos:
        print(f"   {feat}: {coef:.3f}")
        
    print("\n🔍 Top Predictors for NO SALE (-):")
    for coef, feat in top10_neg:
        print(f"   {feat}: {coef:.3f}")

    # 7. Save Artifacts
    if not os.path.exists(model_dir):
        os.makedirs(model_dir)
        
    model_path = os.path.join(model_dir, 'predictor.pkl')
    vec_path = os.path.join(model_dir, 'vectorizer.pkl')
    
    with open(model_path, 'wb') as f:
        pickle.dump(model, f)
    with open(vec_path, 'wb') as f:
        pickle.dump(vectorizer, f)
        
    print(f"\n💾 Model saved to {model_path}")
    print(f"💾 Vectorizer saved to {vec_path}")

if __name__ == "__main__":
    train_model()

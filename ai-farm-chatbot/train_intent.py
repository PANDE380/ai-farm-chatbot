# train_intent.py
import pickle
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from models import SessionLocal, Knowledge

def load_training_data():
    db = SessionLocal()
    rows = db.query(Knowledge).all()
    texts = [r.question for r in rows]
    labels = [r.intent for r in rows]
    return texts, labels

def train_and_save(model_path="intent_model.pkl", vect_path="intent_vectorizer.pkl"):
    X_texts, y = load_training_data()
    if not X_texts:
        raise SystemExit("No training data found in database. Run seed_data.py first.")

    vect = TfidfVectorizer(ngram_range=(1,2), max_features=2000)
    X = vect.fit_transform(X_texts)

    clf = LogisticRegression(max_iter=300)
    clf.fit(X, y)

    with open(model_path, "wb") as f:
        pickle.dump(clf, f)
    with open(vect_path, "wb") as f:
        pickle.dump(vect, f)

    print(f"Saved model to {model_path} and vectorizer to {vect_path}")

if __name__ == "__main__":
    train_and_save()

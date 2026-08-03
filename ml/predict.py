# ml/predict.py
import os
import joblib
import glob

MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models')

def load_latest_model(source_dataset='gmail', algorithm='logistic'):
    """Charge le modèle le plus récent pour une source et un algorithme donnés"""
    pattern = os.path.join(MODEL_DIR, f'model_{source_dataset}_{algorithm}_*.pkl')
    matches = sorted(glob.glob(pattern), reverse=True)  # le plus récent en premier
    if not matches:
        raise FileNotFoundError(f"Aucun modèle trouvé pour {source_dataset}/{algorithm}")
    return joblib.load(matches[0])

def predict_email(text, source_dataset='gmail', algorithm='logistic'):
    model = load_latest_model(source_dataset, algorithm)
    return model.predict([text])[0]

def predict_email_with_confidence(text, source_dataset='gmail', algorithm='logistic'):
    """Retourne le label prédit + la confiance, utile pour prioriser les corrections manuelles"""
    model = load_latest_model(source_dataset, algorithm)
    label = model.predict([text])[0]
    proba = model.predict_proba([text])[0]
    confidence = max(proba)
    return label, confidence

if __name__ == '__main__':
    # exemple d'usage
    sample_text = "Meeting scheduled for tomorrow at 3pm in conference room B"
    label, confidence = predict_email_with_confidence(sample_text, 'enron', 'logistic')
    print(f"Prédiction : {label} (confiance: {confidence:.2%})")
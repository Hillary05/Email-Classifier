import os
import sys
import joblib
from datetime import datetime
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score, precision_recall_fscore_support

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ml.features import load_labeled_emails, get_supabase

MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models')
os.makedirs(MODEL_DIR, exist_ok=True)

def get_classifier(algorithm='logistic'):
    """Retourne le classifieur selon l'algorithme choisi"""
    if algorithm == 'logistic':
        # gère bien le déséquilibre de classes grâce à class_weight='balanced'
        return LogisticRegression(
            class_weight='balanced',
            max_iter=1000,
            random_state=42
        )
    elif algorithm == 'naive_bayes':
        # plus simple et rapide, mais ne gère pas nativement le déséquilibre de classes
        # à utiliser surtout si les classes sont déjà bien réparties dans les données
        return MultinomialNB()
    else:
        raise ValueError(f"Algorithme inconnu : {algorithm}. Choisir 'logistic' ou 'naive_bayes'.")

def train_model(source_dataset='gmail', algorithm='logistic'):
    print(f"Chargement des données labellisées ({source_dataset})...")
    dataset = load_labeled_emails(source_dataset)

    if len(dataset) < 20:
        print("Trop peu de données pour entraîner. Continue le labeling d'abord.")
        return None, None  # ← au lieu de juste `return`

    if len(dataset) < 50:
        print(f"⚠️  Seulement {len(dataset)} mails labellisés. "
              f"Minimum recommandé : 200-300 pour un premier entraînement fiable.")
        if len(dataset) < 20:
            print("Trop peu de données pour entraîner. Continue le labeling d'abord.")
            return

    texts = [row['text'] for row in dataset]
    labels = [row['label'] for row in dataset]

    print(f"{len(texts)} exemples chargés.")
    print("Répartition des classes :")
    for label in set(labels):
        count = labels.count(label)
        print(f"  {label}: {count} ({count/len(labels)*100:.1f}%)")

    # split train/test, stratifié pour préserver la répartition des classes
    X_train, X_test, y_train, y_test = train_test_split(
        texts, labels, test_size=0.2, random_state=42, stratify=labels
    )

    print(f"\nAlgorithme utilisé : {algorithm}")

    # pipeline : vectorizer + modèle, sauvegardés ensemble
    pipeline = Pipeline([
        ('tfidf', TfidfVectorizer(
            max_features=5000,
            ngram_range=(1, 2),
            min_df=2,          # ignore les mots trop rares
            stop_words=None    # on garde tout pour l'instant (multilingue FR/EN/AR)
        )),
        ('clf', get_classifier(algorithm))
    ])

    print("\nEntraînement...")
    pipeline.fit(X_train, y_train)

    print("\nÉvaluation sur le jeu de test...")
    y_pred = pipeline.predict(X_test)

    report = classification_report(y_test, y_pred, zero_division=0)
    print(report)

    accuracy = accuracy_score(y_test, y_pred)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_test, y_pred, average='macro', zero_division=0
    )

    # sauvegarde du modèle versionné
    version = datetime.now().strftime('%Y%m%d_%H%M%S')
    model_path = os.path.join(MODEL_DIR, f'model_{source_dataset}_{algorithm}_{version}.pkl')
    joblib.dump(pipeline, model_path)
    print(f"\nModèle sauvegardé : {model_path}")

    # log dans Supabase pour tracker les expériences
    supabase = get_supabase()
    supabase.table('model_runs').insert({
        'model_version': version,
        'source_dataset': source_dataset,
        'accuracy': float(accuracy),
        'precision_macro': float(precision),
        'recall_macro': float(recall),
        'n_training_samples': len(X_train),
        'notes': f'algorithm={algorithm}',
    }).execute()

    print(f"\n✅ Run enregistré dans model_runs (accuracy: {accuracy:.3f}, f1_macro: {f1:.3f})")

    return pipeline, version

if __name__ == '__main__':
    source = sys.argv[1] if len(sys.argv) > 1 else 'gmail'
    algorithm = sys.argv[2] if len(sys.argv) > 2 else 'logistic'
    train_model(source_dataset=source, algorithm=algorithm)
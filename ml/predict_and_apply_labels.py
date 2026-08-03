import os
import sys
from dotenv import load_dotenv
from supabase import create_client
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ml._train import train_model

load_dotenv()

ALGORITHM = os.environ.get('MODEL_ALGORITHM', 'naive_bayes')  # configurable, cohérent avec ta décision de garder les deux
CONFIDENCE_THRESHOLD = float(os.environ.get('CONFIDENCE_THRESHOLD', '0.6'))

def get_supabase():
    return create_client(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_SECRET_KEY"]
    )

def get_gmail_service():
    creds = Credentials(
        token=None,
        refresh_token=os.environ["GMAIL_REFRESH_TOKEN"],
        client_id=os.environ["GMAIL_CLIENT_ID"],
        client_secret=os.environ["GMAIL_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
    )
    return build('gmail', 'v1', credentials=creds)

def get_unlabeled_emails(supabase):
    """Récupère les mails Gmail qui n'ont encore aucun label (ni manuel ni modèle)"""
    labeled = supabase.table("emails_labeled").select("email_id").execute()
    labeled_ids = [row["email_id"] for row in labeled.data]

    query = supabase.table("emails_raw").select("id, gmail_id, subject, body")
    if labeled_ids:
        query = query.not_.in_("id", labeled_ids)
    result = query.execute()
    return result.data

def ensure_gmail_label_exists(service, label_name, label_cache={}):
    """Crée le label Gmail s'il n'existe pas déjà, retourne son ID"""
    if label_name in label_cache:
        return label_cache[label_name]

    labels = service.users().labels().list(userId='me').execute().get('labels', [])
    for label in labels:
        if label['name'].lower() == label_name.lower():
            label_cache[label_name] = label['id']
            return label['id']

    # crée le label s'il n'existe pas
    new_label = service.users().labels().create(
        userId='me',
        body={'name': label_name, 'labelListVisibility': 'labelShow', 'messageListVisibility': 'show'}
    ).execute()
    label_cache[label_name] = new_label['id']
    return new_label['id']

def apply_gmail_label(service, gmail_id, label_id):
    service.users().messages().modify(
        userId='me',
        id=gmail_id,
        body={'addLabelIds': [label_id]}
    ).execute()

def save_prediction(supabase, email_id, label, confidence):
    supabase.table("emails_labeled").insert({
        "email_id": email_id,
        "label": label,
        "source": "model",
        "confidence": float(confidence),
    }).execute()

def run():
    supabase = get_supabase()

    print(f"Entraînement du modèle (algorithm={ALGORITHM})...")
    pipeline, version = train_model(source_dataset='gmail', algorithm=ALGORITHM)
    if pipeline is None:
        print("Pas assez de données pour entraîner. Arrêt.")
        return

    print("Récupération des mails non labellisés...")
    emails = get_unlabeled_emails(supabase)
    print(f"{len(emails)} mails à traiter.")

    if not emails:
        print("Rien à faire, tous les mails sont déjà labellisés.")
        return

    service = get_gmail_service()

    prefix = "EmailSift/"  # préfixe pour distinguer tes labels auto des labels Gmail natifs
    applied = 0
    skipped_low_confidence = 0

    for email in emails:
        text = f"{email.get('subject') or ''} {email.get('body') or ''}"
        proba = pipeline.predict_proba([text])[0]
        label = pipeline.classes_[proba.argmax()]
        confidence = float(proba.max())

        if confidence < CONFIDENCE_THRESHOLD:
            skipped_low_confidence += 1
            continue  # on ne labellise pas si le modèle n'est pas assez sûr

        label_id = ensure_gmail_label_exists(service, f"{prefix}{label}")
        apply_gmail_label(service, email['gmail_id'], label_id)
        save_prediction(supabase, email['id'], label, confidence)

        applied += 1
        if applied % 20 == 0:
            print(f"  {applied}/{len(emails)} traités...")

    print(f"\n✅ {applied} mails classifiés et labellisés dans Gmail.")
    print(f"⚠️  {skipped_low_confidence} mails ignorés (confiance < {CONFIDENCE_THRESHOLD:.0%}).")

if __name__ == '__main__':
    run()
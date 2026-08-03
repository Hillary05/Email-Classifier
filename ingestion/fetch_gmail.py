import os
import base64
import re
from dotenv import load_dotenv
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from supabase import create_client
from datetime import datetime, timezone
from bs4 import BeautifulSoup
import html

load_dotenv()

def get_gmail_service():
    creds = Credentials(
        token=None,
        refresh_token=os.environ["GMAIL_REFRESH_TOKEN"],
        client_id=os.environ["GMAIL_CLIENT_ID"],
        client_secret=os.environ["GMAIL_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
    )
    return build('gmail', 'v1', credentials=creds)

def get_header(headers, name):
    return next((h['value'] for h in headers if h['name'] == name), None)

def clean_text(text):
    """Nettoie le texte final : URLs, caractères invisibles, espaces"""
    if not text:
        return ''

    text = html.unescape(text)  # décode les entités HTML
    # supprime les URLs (http/https)
    text = re.sub(r'https?://\S+', '', text) 
    # supprime les caractères zero-width et autres invisibles courants
    text = re.sub(r'[\u200b\u200c\u200d\ufeff]', '', text)
    # normalise les espaces multiples
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def clean_html(html_content):
    """Extrait le texte lisible d'un contenu HTML"""
    soup = BeautifulSoup(html_content, 'html.parser')
    for tag in soup(['script', 'style', 'head', 'meta', 'link']):
        tag.decompose()
    text = soup.get_text(separator=' ')
    #text = re.sub(r'\s+', ' ', text).strip()
    return clean_text(text)

def extract_body(payload, snippet=''):
    """Extrait le corps texte, en gérant les mails multipart (plain ou html)"""
    plain_text = None
    html_text = None

    if 'parts' in payload:
        for part in payload['parts']:
            mime_type = part['mimeType']
            data = part['body'].get('data', '')
            if not data:
                continue
            decoded = base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')

            if mime_type == 'text/plain':
                plain_text = decoded
            elif mime_type == 'text/html':
                html_text = decoded
    else:
        data = payload['body'].get('data', '')
        if data:
            decoded = base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')
            if payload['mimeType'] == 'text/html':
                html_text = decoded
            else:
                plain_text = decoded
    # priorité au texte brut, sinon on nettoie le HTML
    if plain_text and plain_text.strip():
        result = clean_text(plain_text)
    elif html_text:
        result = clean_html(html_text)
    else:
        result = ''

    # fallback : si le résultat est vide ou trop court, utilise le snippet Gmail
    if len(result.strip()) < 10 and snippet:
        result = clean_text(snippet)

    return result

def ms_to_iso(ms_timestamp):
    """Convertit un timestamp Gmail (ms depuis epoch, en string) vers ISO 8601"""
    if not ms_timestamp:
        return None
    dt = datetime.fromtimestamp(int(ms_timestamp) / 1000, tz=timezone.utc)
    return dt.isoformat()

def fetch_recent_emails(service, max_results=50, query=None):
    results = service.users().messages().list(
        userId='me', maxResults=max_results, q=query
    ).execute()
    messages = results.get('messages', [])

    emails = []
    for msg in messages:
        detail = service.users().messages().get(
            userId='me', id=msg['id'], format='full'
        ).execute()

        headers = detail['payload']['headers']
        sender = get_header(headers, 'From')
        subject = get_header(headers, 'Subject')

        emails.append({
            'gmail_id': msg['id'],
            'sender': sender,
            'sender_domain': sender.split('@')[-1].strip('>') if sender and '@' in sender else None,
            'subject': subject,
            'body': extract_body(detail['payload'], detail.get('snippet', ''))[:5000],  # on tronque pour rester léger
            'received_at': ms_to_iso(detail.get('internalDate')),
            'has_attachment': any(
                p.get('filename') for p in detail['payload'].get('parts', [])
            ) if 'parts' in detail['payload'] else False,
        })
    return emails

def save_to_supabase(emails):
    supabase = create_client(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_SECRET_KEY"]
    )
    for email in emails:
        # upsert pour éviter les doublons grâce à gmail_id unique
        supabase.table('emails_raw').upsert(
            email, on_conflict='gmail_id'
        ).execute()

if __name__ == '__main__':
    import sys
    service = get_gmail_service()
    query = sys.argv[1] if len(sys.argv) > 1 else None
    emails = fetch_recent_emails(service, max_results=200, query=query)
    save_to_supabase(emails)
    print(f"{len(emails)} mails ingérés." + (f" (requête: {query})" if query else ""))
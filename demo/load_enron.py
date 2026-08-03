import pandas as pd
import email
import re
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ingestion.fetch_gmail import clean_text  # réutilise ta fonction déjà testée

def parse_enron_message(raw_message):
    """Parse un message Enron brut (format RFC 822) en champs structurés"""
    msg = email.message_from_string(raw_message)

    sender = msg.get('From', '')
    subject = msg.get('Subject', '')
    date = msg.get('Date', '')

    # extraction du corps
    if msg.is_multipart():
        body = ''
        for part in msg.walk():
            if part.get_content_type() == 'text/plain':
                body += part.get_payload(decode=True).decode('utf-8', errors='ignore')
    else:
        body = msg.get_payload(decode=True)
        if body:
            body = body.decode('utf-8', errors='ignore')
        else:
            body = msg.get_payload()

    sender_domain = sender.split('@')[-1].strip('>') if sender and '@' in sender else None

    return {
        'sender': sender,
        'sender_domain': sender_domain,
        'subject': clean_text(subject),
        'body': clean_text(body)[:5000],
        'date': date,
    }

def load_enron_sample(csv_path, n_samples=3000, random_state=42):
    """Charge un échantillon aléatoire et diversifié du dataset Enron"""
    print(f"Lecture du CSV ({csv_path})...")
    df = pd.read_csv(csv_path)
    
    print(f"{len(df)} messages au total. Échantillonnage aléatoire...")
    df_sample = df.sample(n=min(n_samples * 2, len(df)), random_state=random_state)

    print(f"Parsing de {len(df_sample)} messages...")
    parsed = []
    for _, row in df_sample.iterrows():
        try:
            result = parse_enron_message(row['message'])
            if result['body'] and len(result['body'].strip()) > 20:
                parsed.append(result)
        except Exception:
            continue

        if len(parsed) >= n_samples:
            break

    print(f"{len(parsed)} messages parsés avec succès.")
    print(f"Expéditeurs uniques : {len(set(e['sender'] for e in parsed))}")
    return parsed

if __name__ == '__main__':
    csv_path = os.path.join(os.path.dirname(__file__), 'data', 'emails.csv')
    emails = load_enron_sample(csv_path, n_samples=3000)

    # sauvegarde intermédiaire en local avant envoi Supabase (pratique pour inspecter/déboguer)
    import json
    output_path = os.path.join(os.path.dirname(__file__), 'data', 'enron_parsed.json')
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(emails, f, ensure_ascii=False, indent=2)
    print(f"Sauvegardé dans {output_path}")
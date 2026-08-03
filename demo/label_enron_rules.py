import json
import os
import re

def score_category(subject, body):
    """Applique des règles heuristiques pour déterminer la catégorie la plus probable"""
    text = f"{subject} {body}".lower()

    # --- Règle 1 : spam ---
    spam_keywords = [
        'click here', 'unsubscribe', 'winner', 'congratulations you',
        'free money', 'viagra', 'lottery', 'act now', 'limited time offer'
    ]
    if any(kw in text for kw in spam_keywords):
        return 'spam'

    # --- Règle 2 : pub (newsletters, promotions) ---
    pub_keywords = [
        'newsletter', 'subscribe', 'promotion', 'discount', 'sale',
        'advertisement', 'catalog', 'special offer'
    ]
    if any(kw in text for kw in pub_keywords):
        return 'pub'

    # --- Règle 3 : meeting (réunions, plannings) ---
    meeting_keywords = [
        'meeting', 'schedule', 'calendar', 'conference call',
        'agenda', 'invite', 'appointment', 'reminder:'
    ]
    if any(kw in subject.lower() for kw in meeting_keywords) or \
       any(kw in text for kw in ['let\'s meet', 'available at', 'conference room']):
        return 'meeting'

    # --- Règle 4 : personnel (informel, hors business) ---
    personnel_keywords = [
        'lol', 'haha', 'weekend', 'vacation', 'birthday', 'party',
        'lunch?', 'dinner?', 'how are you', 'family'
    ]
    if any(kw in text for kw in personnel_keywords) and len(body) < 500:
        return 'personnel'

    # --- Règle 5 : pro (par défaut pour le reste) ---
    # la majorité des mails Enron sont du contenu business (deals, reporting, contrats)
    return 'pro'

def label_dataset(input_path, output_path):
    with open(input_path, 'r', encoding='utf-8') as f:
        emails = json.load(f)

    for email in emails:
        email['label'] = score_category(email.get('subject', ''), email.get('body', ''))
        email['label_source'] = 'rule_based'

    # statistiques
    from collections import Counter
    counts = Counter(e['label'] for e in emails)
    print("Répartition après labeling automatique :")
    for label, count in counts.most_common():
        print(f"  {label}: {count} ({count/len(emails)*100:.1f}%)")

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(emails, f, ensure_ascii=False, indent=2)
    print(f"\nSauvegardé dans {output_path}")

    return emails

if __name__ == '__main__':
    base_dir = os.path.dirname(os.path.abspath(__file__))
    input_path = os.path.join(base_dir, 'data', 'enron_parsed.json')
    output_path = os.path.join(base_dir, 'data', 'enron_labeled.json')
    label_dataset(input_path, output_path)
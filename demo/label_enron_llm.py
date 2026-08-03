import os
import json
import time
from dotenv import load_dotenv
from groq import Groq
from supabase import create_client

load_dotenv()

client = Groq(api_key=os.environ["GROQ_API_KEY"])
supabase = create_client(
    os.environ["SUPABASE_URL"],
    os.environ["SUPABASE_SECRET_KEY"]
)

CATEGORIES = ['pro', 'pub', 'meeting', 'spam', 'personnel']

# délai entre chaque requête, en secondes — ajuste selon la limite réelle de ton tier
DELAY_BETWEEN_REQUESTS = 2.5  # ~24 req/min, sous la limite typique de 30/min

PROMPT_TEMPLATE = """Classify this email into exactly one category: pro, pub, meeting, spam, personnel.

- pro: emails about work topics — business deals, projects, reports, internal company matters, 
  administrative/HR communications. This includes informal or casually-worded messages, AS LONG AS 
  the subject matter is work-related. Tone does not matter, topic does.
- pub: newsletters, promotions, e-commerce confirmations, subscriptions, marketing content
- meeting: meeting invites, scheduling requests, calendar coordination
- spam: scams, lottery, phishing, clearly fraudulent or unsolicited junk content
- personnel: messages about NON-work topics — personal life, family, jokes unrelated to work, 
  social plans, chain emails/forwards with no business content. The subject matter itself must 
  be personal, not just the tone.

Important: A casually-worded work email (e.g. joking with a colleague about a business topic) 
is still "pro", not "personnel". Only classify as "personnel" if the actual topic/content is 
non-work-related.

Subject: {subject}
Body: {body}

Respond with only the category name, nothing else."""

def get_manually_labeled_subjects():
    """Récupère les mails déjà labellisés manuellement, pour les exclure"""
    result = supabase.table("enron_labeling_sample").select(
        "subject, sender, label"
    ).not_.is_("label", "null").execute()
    # on utilise (subject, sender) comme clé approximative d'identification
    return {(row['subject'], row['sender']): row['label'] for row in result.data}

def classify_email(subject, body, retries=5):
    prompt = PROMPT_TEMPLATE.format(subject=subject[:200], body=body[:800])

    for attempt in range(retries):
        try:
            response = client.chat.completions.create(
                model="llama-3.1-8b-instant",  # rapide et gratuit, suffisant pour ce type de tâche
                max_tokens=10,
                messages=[{"role": "user", "content": prompt}]
            )
            label = response.choices[0].message.content.strip().lower()

            if label not in CATEGORIES:
                return 'pro'
            return label

        except Exception as e:
            error_str = str(e).lower()
            if 'rate limit' in error_str or '429' in error_str:
                print(f"Détail erreur: {e}")
                wait = 30 * (attempt + 1)  # backoff plus généreux : 30s, 60s, 90s...
                print(f"Rate limit atteint, attente {wait}s...")
                time.sleep(wait)
            else:
                print(f"Erreur: {e}, tentative {attempt + 1}/{retries}")
                time.sleep(5)

    return 'pro'

def label_dataset(input_path, output_path, n_samples=1000, checkpoint_every=50):
    with open(input_path, 'r', encoding='utf-8') as f:
        all_emails = json.load(f)

    manual_labels = get_manually_labeled_subjects()
    print(f"{len(manual_labels)} mails déjà labellisés manuellement, seront exclus.")

    # filtre les mails déjà labellisés manuellement AVANT de prendre les n_samples
    remaining_emails = [
        e for e in all_emails
        if (e.get('subject'), e.get('sender')) not in manual_labels
    ]
    emails = remaining_emails[:n_samples]

    print(f"{len(emails)} mails à classifier par LLM (délai {DELAY_BETWEEN_REQUESTS}s entre requêtes)...")
    estimated_minutes = (len(emails) * DELAY_BETWEEN_REQUESTS) / 60
    print(f"Temps estimé : ~{estimated_minutes:.0f} minutes\n")

    for i, email in enumerate(emails):
        email['label'] = classify_email(email.get('subject', ''), email.get('body', ''))
        email['label_source'] = 'llm_zero_shot_groq'

        if (i + 1) % checkpoint_every == 0:
            print(f"  {i + 1}/{len(emails)} traités...")
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(emails, f, ensure_ascii=False, indent=2)

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(emails, f, ensure_ascii=False, indent=2)

    from collections import Counter
    counts = Counter(e['label'] for e in emails)
    print("\nRépartition finale (LLM uniquement) :")
    for label, count in counts.most_common():
        print(f"  {label}: {count} ({count/len(emails)*100:.1f}%)")

    return emails

if __name__ == '__main__':
    base_dir = os.path.dirname(os.path.abspath(__file__))
    input_path = os.path.join(base_dir, 'data', 'enron_parsed.json')
    output_path = os.path.join(base_dir, 'data', 'enron_labeled_llm.json')
    label_dataset(input_path, output_path, n_samples=1000)
import os
import json
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase = create_client(
    os.environ["SUPABASE_URL"],
    os.environ["SUPABASE_SECRET_KEY"]
)

def get_manual_labels():
    """Récupère les mails labellisés manuellement depuis enron_labeling_sample"""
    result = supabase.table("enron_labeling_sample").select("*").not_.is_(
        "label", "null"
    ).execute()
    return result.data

def load_llm_labels(json_path):
    """Charge les mails labellisés par le LLM depuis le fichier JSON"""
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)

def push_to_demo(records, batch_size=50):
    """Envoie les mails vers emails_demo par lots"""
    inserted = 0
    for i in range(0, len(records), batch_size):
        batch = records[i:i + batch_size]
        supabase.table("emails_demo").insert(batch).execute()
        inserted += len(batch)
        print(f"  {inserted}/{len(records)} mails envoyés...")
    return inserted

if __name__ == '__main__':
    base_dir = os.path.dirname(os.path.abspath(__file__))
    llm_path = os.path.join(base_dir, 'data', 'enron_labeled_llm.json')

    # --- 1. Mails labellisés manuellement ---
    print("Récupération des mails labellisés manuellement...")
    manual_emails = get_manual_labels()
    print(f"{len(manual_emails)} mails manuels trouvés.\n")

    manual_records = [{
        'source': 'enron',
        'sender': e.get('sender'),
        'sender_domain': e.get('sender_domain'),
        'subject': e.get('subject'),
        'body': e.get('body'),
        'label': e.get('label'),
        'language': 'en',
        'label_source': 'manual',
    } for e in manual_emails]

    # --- 2. Mails labellisés par le LLM ---
    print("Chargement des mails labellisés par le LLM...")
    llm_emails = load_llm_labels(llm_path)
    print(f"{len(llm_emails)} mails LLM trouvés.\n")

    llm_records = [{
        'source': 'enron',
        'sender': e.get('sender'),
        'sender_domain': e.get('sender_domain'),
        'subject': e.get('subject'),
        'body': e.get('body'),
        'label': e.get('label'),
        'language': 'en',
        'label_source': 'llm_zero_shot_groq',
    } for e in llm_emails]

    # --- 3. Fusion et envoi ---
    all_records = manual_records + llm_records
    print(f"Total à envoyer vers emails_demo : {len(all_records)} mails\n")

    total_inserted = push_to_demo(all_records)
    print(f"\n✅ {total_inserted} mails envoyés vers emails_demo.")

    # statistiques finales
    from collections import Counter
    counts = Counter(r['label'] for r in all_records)
    print("\nRépartition finale dans emails_demo (source=enron) :")
    for label, count in counts.most_common():
        print(f"  {label}: {count} ({count/len(all_records)*100:.1f}%)")
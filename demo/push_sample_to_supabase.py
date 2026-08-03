import json
import os
from supabase import create_client
from dotenv import load_dotenv

load_dotenv()

def push_sample(json_path):
    supabase = create_client(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_SECRET_KEY"]
    )

    with open(json_path, 'r', encoding='utf-8') as f:
        emails = json.load(f)

    for email in emails:
        supabase.table('enron_labeling_sample').insert({
            'temp_id': email['temp_id'],
            'sender': email['sender'],
            'sender_domain': email['sender_domain'],
            'subject': email['subject'],
            'body': email['body'],
        }).execute()

    print(f"{len(emails)} mails envoyés vers enron_labeling_sample.")

if __name__ == '__main__':
    base_dir = os.path.dirname(os.path.abspath(__file__))
    push_sample(os.path.join(base_dir, 'data', 'enron_sample_to_label.json'))
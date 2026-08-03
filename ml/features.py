import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

def get_supabase():
    return create_client(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_SECRET_KEY"]
    )

def load_labeled_emails(source_dataset='gmail'):
    """Récupère les mails labellisés, en s'adaptant à la source (gmail ou enron)"""
    supabase = get_supabase()

    if source_dataset == 'enron':
        return _load_enron_emails(supabase)
    else:
        return _load_gmail_emails(supabase)

def _load_gmail_emails(supabase):
    """Charge les mails Gmail labellisés (emails_labeled + emails_raw)"""
    labeled = supabase.table('emails_labeled').select('email_id, label').eq(
        'source', 'manual'
    ).execute()

    if not labeled.data:
        return []

    email_ids = [row['email_id'] for row in labeled.data]
    label_map = {row['email_id']: row['label'] for row in labeled.data}

    emails = []
    for i in range(0, len(email_ids), 100):
        batch_ids = email_ids[i:i+100]
        result = supabase.table('emails_raw').select(
            'id, subject, body, sender_domain'
        ).in_('id', batch_ids).execute()
        emails.extend(result.data)

    dataset = []
    for email in emails:
        text = f"{email.get('subject') or ''} {email.get('body') or ''}"
        dataset.append({
            'text': text,
            'label': label_map[email['id']],
            'sender_domain': email.get('sender_domain') or ''
        })

    return dataset

def _load_enron_emails(supabase):
    """Charge les mails Enron labellisés depuis emails_demo (pagination incluse)"""
    dataset = []
    page_size = 1000
    offset = 0

    while True:
        result = supabase.table('emails_demo').select(
            'subject, body, label, sender_domain'
        ).eq('source', 'enron').not_.is_('label', 'null').range(
            offset, offset + page_size - 1
        ).execute()

        if not result.data:
            break

        for email in result.data:
            text = f"{email.get('subject') or ''} {email.get('body') or ''}"
            dataset.append({
                'text': text,
                'label': email['label'],
                'sender_domain': email.get('sender_domain') or ''
            })

        if len(result.data) < page_size:
            break
        offset += page_size

    return dataset

# def load_labeled_emails(source_dataset='gmail'):
#     """Récupère les mails labellisés avec leur texte, en gérant la pagination"""
#     supabase = get_supabase()

#     # récupère tous les labels manuels
#     labeled = supabase.table('emails_labeled').select('email_id, label').eq(
#         'source', 'manual'
#     ).execute()

#     if not labeled.data:
#         return []

#     email_ids = [row['email_id'] for row in labeled.data]
#     label_map = {row['email_id']: row['label'] for row in labeled.data}

#     # récupère les emails correspondants (par lots de 100 pour éviter les limites d'URL)
#     emails = []
#     for i in range(0, len(email_ids), 100):
#         batch_ids = email_ids[i:i+100]
#         result = supabase.table('emails_raw').select(
#             'id, subject, body, sender_domain'
#         ).in_('id', batch_ids).execute()
#         emails.extend(result.data)

#     # combine texte + label
#     dataset = []
#     for email in emails:
#         text = f"{email.get('subject') or ''} {email.get('body') or ''}"
#         dataset.append({
#             'text': text,
#             'label': label_map[email['id']],
#             'sender_domain': email.get('sender_domain') or ''
#         })

#     return dataset
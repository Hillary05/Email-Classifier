import json

with open('demo/data/enron_labeled_llm.json', 'r', encoding='utf-8') as f:
    emails = json.load(f)

personnel_emails = [e for e in emails if e['label'] == 'personnel']
print(f"{len(personnel_emails)} mails classés 'personnel'\n")

for e in personnel_emails[:10]:
    print(f"Subject: {e['subject']}")
    print(f"Body: {e['body'][:150]}...")
    print("---")
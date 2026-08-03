import json
import random
import os

def create_labeling_sample(input_path, output_path, n=300, seed=42):
    with open(input_path, 'r', encoding='utf-8') as f:
        emails = json.load(f)

    random.seed(seed)
    sample = random.sample(emails, min(n, len(emails)))

    # ajoute un id temporaire pour le tracking
    for i, email in enumerate(sample):
        email['temp_id'] = i

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(sample, f, ensure_ascii=False, indent=2)

    print(f"{len(sample)} mails échantillonnés pour labeling manuel.")

if __name__ == '__main__':
    base_dir = os.path.dirname(os.path.abspath(__file__))
    create_labeling_sample(
        os.path.join(base_dir, 'data', 'enron_parsed.json'),
        os.path.join(base_dir, 'data', 'enron_sample_to_label.json'),
        n=300
    )
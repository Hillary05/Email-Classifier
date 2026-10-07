# 📧 EmailSift — Classification automatique d'emails

> Pipeline data de bout en bout : ingestion Gmail, nettoyage, labeling, entraînement, prédiction automatisée et application des labels dans la boîte mail. Coût d'infrastructure : **0 €**.

Projet personnel réalisé dans le cadre de ma spécialisation en **data engineering** (cycle ingénieur Data & IoT).

---

## Pourquoi ce projet

Une boîte mail déborde vite : publicités, notifications, offres d'emploi, mails universitaires, et les quelques mails vraiment importants noyés dedans. Gmail propose déjà des catégories natives (Principale, Promotions, Réseaux sociaux...), mais elles restent **génériques** : elles ne savent pas distinguer une convocation d'examen d'une newsletter d'école, ni une réponse de recruteur d'une alerte LinkedIn.

EmailSift entraîne un modèle sur **mes propres mails et mes propres catégories**, puis applique automatiquement les labels dans Gmail.

L'objectif n'est pas d'inventer un produit qui n'existe pas, mais de **construire et justifier un pipeline data complet** : ingestion, qualité des données, labeling, modélisation, évaluation honnête, orchestration, sécurité.

---

## Architecture

```mermaid
flowchart LR
    G[Gmail API<br/>OAuth2] --> I[Ingestion<br/>+ nettoyage]
    I --> S[(Supabase<br/>PostgreSQL)]
    S --> L[Labeling manuel<br/>Streamlit]
    L --> S
    S --> T[Entraînement<br/>TF-IDF + modèle]
    T --> P[Prédiction<br/>seuil de confiance]
    P --> G2[Labels Gmail<br/>EmailSift/...]
    P --> S

    E[Dataset Enron] --> EL[Labeling hybride<br/>manuel + LLM]
    EL --> D[(emails_demo<br/>lecture publique)]
    D --> TE[Modèle Enron]
```

Deux flux **volontairement séparés** :

| | Gmail (usage réel) | Enron (démo publique) |
|---|---|---|
| Données | Ma vraie boîte mail, privées | Dataset public de recherche |
| Catégories | `offres_emploi`, `notifications`, `important`, `pub`, `scolaire`, `pro`, `spam` | `pro`, `pub`, `meeting`, `spam`, `personnel` |
| Tables Supabase | `emails_raw`, `emails_labeled` (privées) | `emails_demo` (lecture publique) |
| Modèle | Entraîné sur mes mails | Entraîné sur Enron |

Deux modèles distincts plutôt qu'un seul : les vocabulaires, les langues et les catégories n'ont rien à voir (jargon de trading des années 2000 contre candidatures et mails universitaires). Un modèle unique aurait appris la *source* plutôt que la *catégorie*.

---

## Stack

| Brique | Outil | Pourquoi |
|---|---|---|
| Source des données | Gmail API (OAuth2) | Accès propre, sans mot de passe |
| Stockage | Supabase (PostgreSQL) | Free tier, SQL standard, RLS |
| Traitement | Python, BeautifulSoup | Nettoyage de HTML marketing |
| ML | scikit-learn (TF-IDF, Naive Bayes, Logistic Regression) | Modèles simples, explicables, rapides |
| Labeling | Streamlit (outil local) | Labeliser 350+ mails en quelques secondes chacun |
| Labeling LLM | Groq (`llama-3.1-8b-instant`) | Free tier, zero-shot |
| Orchestration | GitHub Actions (cron) | Gratuit, sans carte bancaire, CI/CD |

---

## Structure du dépôt

```
Email-Classifier/
├── .github/workflows/
│   ├── ingest_gmail.yml            # ingestion planifiée
│   └── predict_and_label.yml       # ingestion + entraînement + labels Gmail
├── ingestion/
│   ├── fetch_gmail.py              # API Gmail, nettoyage, upsert Supabase
│   └── generate_token.py           # génération du refresh token (une fois, en local)
├── labeling/
│   ├── label_tool.py               # labeling des mails Gmail
│   └── label_tool_enron.py         # labeling de l'échantillon Enron
├── ml/
│   ├── features.py                 # chargement des données (Gmail / Enron)
│   ├── train.py                    # entraînement + évaluation + log des runs
│   ├── predict.py                  # prédiction avec choix du modèle
│   └── predict_and_apply_labels.py # prédiction + application des labels Gmail
├── demo/
│   ├── load_enron.py               # parsing du CSV Enron
│   ├── label_enron_llm.py          # labeling zero-shot via LLM
│   └── push_to_emails_demo.py      # envoi vers la table publique
├── dashboard/                      # dashboard Streamlit (à venir)
├── labeling_guidelines.md          # règles de labeling et cas ambigus
├── requirements.txt
└── .env.example
```

---

## Le pipeline en détail

### 1. Ingestion (Gmail → Supabase)

- Authentification **OAuth2** avec refresh token stocké en secret (jamais dans le code).
- Récupération des métadonnées : expéditeur, domaine, objet, corps, date, pièces jointes.
- `upsert` sur `gmail_id` : l'ingestion est **idempotente**, relancer le script ne crée pas de doublons.
- Possibilité de cibler une requête Gmail (`python ingestion/fetch_gmail.py "candidature OR entretien"`) pour aller chercher des exemples de catégories rares dans tout l'historique.

**Nettoyage des mails réels** (la partie la moins glamour et la plus formatrice) :

| Problème rencontré | Solution |
|---|---|
| Newsletters en HTML pur, corps illisible | Extraction du texte avec BeautifulSoup, priorité au `text/plain` quand il existe |
| URLs de tracking interminables (`click.sfmc...`) | Suppression par regex de toutes les URLs |
| Caractères invisibles (`&zwnj;`, zero-width) utilisés pour les « preheaders » | Suppression des caractères Unicode zero-width |
| Entités HTML échappées (`&#39;`) | `html.unescape` |
| Corps vide (mails 100 % images) | Repli sur le `snippet` fourni par Gmail |
| Timestamp Gmail en millisecondes | Conversion en ISO 8601 UTC avant insertion |

### 2. Modèle de données

- `emails_raw` : données brutes, jamais modifiées.
- `emails_labeled` : labels séparés des données brutes, avec `source` (`manual` / `model`) et `confidence`. Un mail peut être re-labellisé sans perdre l'historique.
- `categories` : catégories gérées dynamiquement depuis l'outil de labeling.
- `model_runs` : trace de chaque entraînement (algorithme, métriques, taille du jeu), un mini-tracking d'expériences.
- `emails_demo` : dataset Enron, seule table avec lecture publique.

### 3. Labeling

**Gmail (manuel).** Un outil Streamlit local affiche un mail à la fois avec un bouton par catégorie, une barre de progression, un filtre par mot-clé et l'ajout de catégories à la volée. **359 mails labellisés** à la main.

**Enron (hybride).** Voir la section suivante.

### 4. Entraînement

Pipeline scikit-learn unique (`TfidfVectorizer` 1-2 grammes, `min_df=2`) suivi d'un classifieur interchangeable, avec split stratifié 80/20 et `random_state=42`. Le vectoriseur et le modèle sont sauvegardés **ensemble** pour éviter toute désynchronisation en production. Chaque run est enregistré dans `model_runs`.

```bash
python ml/train.py gmail logistic
python ml/train.py enron naive_bayes
```

### 5. Prédiction et automatisation

Un workflow GitHub Actions quotidien :

1. ingère les nouveaux mails ;
2. réentraîne le modèle (quelques secondes sur ce volume, donc pas de stockage de modèle à gérer) ;
3. prédit les mails non labellisés ;
4. applique les labels Gmail sous le préfixe `EmailSift/` (pour ne jamais se mélanger aux labels existants) ;
5. enregistre les prédictions avec leur confiance.

Un **seuil de confiance** (`CONFIDENCE_THRESHOLD`, 0,6 par défaut) évite d'étiqueter automatiquement un mail quand le modèle hésite. Le nombre de mails ignorés est affiché dans les logs, utile pour détecter un modèle qui a besoin de plus de données.

---

## Le dataset de démo Enron

Le dataset Enron (~517 000 mails) n'est pas étiqueté. Voici la démarche suivie, y compris les échecs.

1. **Échantillonnage aléatoire reproductible** (`seed=42`) de 3 000 mails. Une première lecture séquentielle du CSV ne donnait qu'un seul expéditeur ; après tirage aléatoire : **1 219 expéditeurs uniques**.
2. **Première tentative : règles à mots-clés.** Échec : sur 10 mails classés `spam`, un seul l'était vraiment (newsletters, rapports de marché et confirmations de commande étaient pris pour du spam).
3. **Labeling zero-shot par LLM** (Groq, `llama-3.1-8b-instant`) sur 1 000 mails, en complément de **47 mails labellisés à la main** qui font autorité (exclus du batch LLM).
4. **Correction du prompt.** Premier résultat : 28,5 % de `personnel`, anormalement haut. L'inspection a montré que le LLM confondait *ton informel* et *sujet personnel*. Après précision du prompt (« le sujet compte, pas le ton »), `personnel` est tombé à 11 %, avec un échantillon vérifié cohérent.
5. **Validation par échantillonnage** : environ 30 mails relus à la main, taux d'erreur estimé à **5-10 %**, essentiellement des cas limites (une lettre ouverte insistante classée `spam`, un brouillon de lettre commerciale classé `pub`).

Répartition finale dans `emails_demo` (1 047 mails) :

| Catégorie | Nombre | Part |
|---|---|---|
| pro | 828 | 79,1 % |
| personnel | 127 | 12,1 % |
| pub | 41 | 3,9 % |
| meeting | 30 | 2,9 % |
| spam | 21 | 2,0 % |

Chaque ligne conserve sa méthode de labeling (`label_source`) pour garder la traçabilité.

---

## Résultats

### Jeux de données Gmail

| Catégorie | Mails | Part |
|---|---|---|
| offres_emploi | 120 | 33,4 % |
| important | 78 | 21,7 % |
| notifications | 69 | 19,2 % |
| pub | 56 | 15,6 % |
| scolaire | 21 | 5,8 % |
| spam | 8 | 2,2 % |
| pro | 7 | 1,9 % |

### Comparaison des algorithmes

| Source | Algorithme | Accuracy | F1 macro |
|---|---|---|---|
| Enron | Naive Bayes | 0,790 | 0,177 |
| Enron | **Logistic Regression** (`class_weight='balanced'`) | 0,824 | **0,601** |
| Gmail | Naive Bayes | 0,917 | 0,638 |
| Gmail | Logistic Regression (`class_weight='balanced'`) | 0,889 | **0,749** |

**Enron : l'accuracy est trompeuse.** Avec 79 % de mails `pro`, Naive Bayes prédisait `pro` pour presque tout : 79 % d'accuracy sans rien avoir appris (F1 de 0 sur les quatre autres catégories). Le rééquilibrage des classes fait passer le F1 macro de 0,18 à 0,60 et « débloque » `pub` (0,67), `spam` (0,57), `personnel` (0,47) et `meeting` (0,40).

**Gmail : un vrai compromis.** La régression logistique gagne en F1 macro (détection de `spam`, F1 de 0 à 0,57 ; `scolaire`, de 0,67 à 1,00), mais le recall sur `important` chute de 1,00 à 0,62. Une métrique agrégée peut cacher un arbitrage métier : rater des mails importants coûte plus cher que mal classer une pub. **Les deux modèles Gmail sont donc conservés**, le choix en production est configurable (`MODEL_ALGORITHM`).

> ⚠️ Les jeux de test sont petits (72 mails pour Gmail, 210 pour Enron) : certaines catégories n'y comptent que 1 à 6 exemples. Ces métriques sont des **indicateurs**, pas des garanties.

---

## Décisions techniques et enseignements

- **Séparer données brutes et labels** : traçabilité, re-labeling possible, distinction manuel/modèle.
- **Le F1 macro plutôt que l'accuracy** dès que les classes sont déséquilibrées.
- **Un labeling humain reste la référence** : le LLM sert à passer à l'échelle, jamais à écraser un label manuel.
- **Éviter le biais de sélection** : échantillon aléatoire en base, compléments ciblés assumés et documentés (recherche par mots-clés sur Gmail pour les catégories rares).
- **Scripts reprenables** : le labeling LLM sauvegarde sa progression et reprend où il s'est arrêté. Utile quand le free tier a un quota **journalier** de tokens (500 000 sur Groq) en plus des limites par minute.
- **Dépendances** : `requirements.txt` limité aux dépendances directes, sans versions épinglées issues d'un `pip freeze` local (qui avait cassé le workflow à cause de versions incompatibles avec Python 3.11).
- **Pas de modèle déployé séparément** : à ce volume, réentraîner à chaque run est plus simple et plus robuste que gérer un registre de modèles.

---

## Sécurité et confidentialité

- Aucun secret dans le dépôt : `.env` et `credentials.json` sont ignorés par git, les secrets de CI sont dans GitHub Actions.
- **Row Level Security activé sur toutes les tables.** Les tables privées n'ont aucune policy (inaccessibles avec la clé publique) ; seule `emails_demo` a une policy de lecture.
- Clé `secret` (accès complet) réservée aux scripts backend, clé `publishable` réservée à la lecture publique.
- **Le dashboard public ne lira que `emails_demo`** (données Enron), jamais mes mails réels.

---

## Limites connues

- **Catégories sous-représentées** : `pro` (7 exemples) et `spam` (8) côté Gmail. Le modèle n'y est pas fiable. Causes probables : peu de candidatures sur la période ingérée, et Gmail filtre déjà le spam en amont (dossier Spam non ingéré).
- **Token OAuth limité à 7 jours** : l'app Google reste en mode « Testing » (la publication exigerait une vérification Google disproportionnée pour un projet personnel). Le refresh token doit être régénéré chaque semaine (`python ingestion/generate_token.py`) puis le secret GitHub `GMAIL_REFRESH_TOKEN` mis à jour.
- **Saisonnalité** : le modèle a été entraîné pendant les vacances ; la fiabilité sur `scolaire` ne pourra être réévaluée qu'à la rentrée.
- **Labels Enron produits par un LLM** : erreur estimée à 5-10 %, validée sur un petit échantillon seulement.
- **Multilingue** : mails en français, anglais et un peu d'arabe, mais TF-IDF classique, sans modèle de langue multilingue.

---

## Installation et utilisation

```bash
git clone https://github.com/Hillary05/Email-Classifier.git
cd Email-Classifier
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env   # puis renseigner les variables
```

Variables d'environnement :

```
GMAIL_CLIENT_ID=
GMAIL_CLIENT_SECRET=
GMAIL_REFRESH_TOKEN=
SUPABASE_URL=
SUPABASE_SECRET_KEY=
GROQ_API_KEY=          # uniquement pour le labeling LLM d'Enron
```

Étapes :

1. Créer un projet Google Cloud, activer la Gmail API, créer des identifiants OAuth « Desktop app », ajouter son compte comme *test user*.
2. `python ingestion/generate_token.py` pour obtenir le refresh token.
3. Créer les tables dans Supabase (activer le RLS automatique).
4. `python ingestion/fetch_gmail.py` puis `streamlit run labeling/label_tool.py`.
5. `python ml/train.py gmail logistic` pour entraîner et évaluer.
6. Ajouter les secrets dans GitHub (Settings → Secrets and variables → Actions) pour activer l'automatisation.

---

## Roadmap

- [ ] Dashboard Streamlit public sur `emails_demo` (répartition des catégories, métriques, essai de prédiction)
- [ ] Boucle de feedback : les corrections manuelles réalimentent le réentraînement
- [ ] Ingérer le dossier Spam et élargir la fenêtre temporelle pour renforcer `pro` et `spam`
- [ ] Embeddings multilingues (sentence-transformers) en comparaison de TF-IDF
- [ ] Tests unitaires du nettoyage et de la chaîne de prédiction
- [ ] Monitoring de dérive (part de mails sous le seuil de confiance dans le temps)

---

## Auteure

**Hillary** — étudiante ingénieure Data & IoT, orientée data engineering.

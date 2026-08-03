import streamlit as st
from supabase import create_client
import os
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="Email Labeling Tool", layout="centered")

@st.cache_resource
def get_supabase():
    return create_client(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_SECRET_KEY"]
    )

supabase = get_supabase()

def get_categories():
    result = supabase.table("categories").select("name").order("name").execute()
    return [row["name"] for row in result.data]

def add_category(name):
    name = name.strip().lower()
    if name:
        supabase.table("categories").upsert({"name": name}, on_conflict="name").execute()

def get_next_unlabeled_email(keyword_filter=None):
    """Récupère un mail non labellisé, optionnellement filtré par mot-clé"""
    labeled = supabase.table("emails_labeled").select("email_id").execute()
    labeled_ids = [row["email_id"] for row in labeled.data]

    query = supabase.table("emails_raw").select("*").order("id")
    if labeled_ids:
        query = query.not_.in_("id", labeled_ids)

    if keyword_filter:
        # recherche insensible à la casse dans subject OU body
        query = query.or_(
            f"subject.ilike.%{keyword_filter}%,body.ilike.%{keyword_filter}%"
        )

    result = query.limit(1).execute()
    return result.data[0] if result.data else None

def save_label(email_id, label):
    supabase.table("emails_labeled").insert({
        "email_id": email_id,
        "label": label,
        "source": "manual"
    }).execute()

def get_progress():
    total = supabase.table("emails_raw").select("id", count="exact").execute()
    labeled = supabase.table("emails_labeled").select("id", count="exact").execute()
    return labeled.count, total.count

# --- Interface ---
st.title("📧 Email Labeling Tool")

labeled_count, total_count = get_progress()
st.progress(labeled_count / total_count if total_count else 0)
st.caption(f"{labeled_count} / {total_count} mails labellisés")

# --- Gestion des catégories, dans la barre latérale ---
with st.sidebar:
    st.subheader("Catégories")
    categories = get_categories()
    for cat in categories:
        st.text(f"• {cat}")

    st.divider()
    new_cat = st.text_input("Nouvelle catégorie", key="new_cat_input")
    if st.button("➕ Ajouter"):
        if new_cat.strip():
            add_category(new_cat)
            st.success(f"Catégorie '{new_cat.strip().lower()}' ajoutée")
            st.rerun()

with st.sidebar:
    st.divider()
    st.subheader("Filtrer par mot-clé")
    keyword = st.text_input("Chercher dans sujet/corps", key="keyword_filter")

# --- Labeling ---
email = get_next_unlabeled_email(keyword_filter=keyword if keyword else None)
categories = get_categories()  # rechargé au cas où on vient d'en ajouter une catégorie

if email is None:
    st.success("🎉 Tous les mails sont labellisés !")
else:
    st.subheader(email.get("subject") or "(sans objet)")
    st.text(f"De : {email.get('sender')}")
    st.text(f"Reçu le : {email.get('received_at')}")

    with st.expander("Voir le corps du mail", expanded=True):
        body = email.get("body") or ""
        st.text(body[:1500] + ("..." if len(body) > 1500 else ""))

    st.divider()
    st.write("**Catégorie :**")

    # affiche les boutons sur plusieurs lignes de 3 si beaucoup de catégories
    n_cols = 3
    for i in range(0, len(categories), n_cols):
        row_cats = categories[i:i+n_cols]
        cols = st.columns(n_cols)
        for j, label in enumerate(row_cats):
            if cols[j].button(label, use_container_width=True, key=f"btn_{label}_{email['id']}"):
                save_label(email["id"], label)
                st.rerun()

    st.divider()
    if st.button("⏭️ Passer ce mail (skip, sans label)"):
        st.rerun()
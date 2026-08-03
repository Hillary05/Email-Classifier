import streamlit as st
from supabase import create_client
import os
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="Enron Labeling Tool", layout="centered")

CATEGORIES = ['pro', 'pub', 'meeting', 'spam', 'personnel']

@st.cache_resource
def get_supabase():
    return create_client(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_SECRET_KEY"]
    )

supabase = get_supabase()

# initialise la liste des mails skippés pour cette session
if "skipped_ids" not in st.session_state:
    st.session_state.skipped_ids = []

def get_next_unlabeled_email(keyword_filter=None):
    query = supabase.table("enron_labeling_sample").select("*").is_("label", "null")
    if keyword_filter:
        query = query.or_(
            f"subject.ilike.%{keyword_filter}%,body.ilike.%{keyword_filter}%"
        )
    if st.session_state.skipped_ids:
        query = query.not_.in_("id", st.session_state.skipped_ids)
    result = query.order("id").limit(1).execute()
    return result.data[0] if result.data else None

def save_label(email_id, label):
    supabase.table("enron_labeling_sample").update({
        "label": label,
        "labeled_at": "now()"
    }).eq("id", email_id).execute()

def get_progress():
    total = supabase.table("enron_labeling_sample").select("id", count="exact").execute()
    labeled = supabase.table("enron_labeling_sample").select(
        "id", count="exact"
    ).not_.is_("label", "null").execute()
    return labeled.count, total.count

# --- Interface ---
st.title("📧 Enron Labeling Tool")

labeled_count, total_count = get_progress()
st.progress(labeled_count / total_count if total_count else 0)
st.caption(f"{labeled_count} / {total_count} mails labellisés "
           f"({len(st.session_state.skipped_ids)} passés cette session)")

with st.sidebar:
    st.subheader("Catégories")
    for cat in CATEGORIES:
        st.text(f"• {cat}")

    st.divider()
    st.subheader("Filtrer par mot-clé")
    keyword = st.text_input("Chercher dans sujet/corps", key="keyword_filter")

    st.divider()
    if st.button("🔄 Réinitialiser les mails passés"):
        st.session_state.skipped_ids = []
        st.rerun()

# --- Labeling ---
email = get_next_unlabeled_email(keyword_filter=keyword if keyword else None)

if email is None:
    st.success("🎉 Tous les mails sont labellisés (ou passés) !")
else:
    st.subheader(email.get("subject") or "(sans objet)")
    st.text(f"De : {email.get('sender')}")

    with st.expander("Voir le corps du mail", expanded=True):
        body = email.get("body") or ""
        st.text(body[:1500] + ("..." if len(body) > 1500 else ""))

    st.divider()
    st.write("**Catégorie :**")

    n_cols = 3
    for i in range(0, len(CATEGORIES), n_cols):
        row_cats = CATEGORIES[i:i+n_cols]
        cols = st.columns(n_cols)
        for j, label in enumerate(row_cats):
            if cols[j].button(label, use_container_width=True, key=f"btn_{label}_{email['id']}"):
                save_label(email["id"], label)
                st.rerun()

    st.divider()
    if st.button("⏭️ Passer ce mail (skip, sans label)"):
        st.session_state.skipped_ids.append(email["id"])
        st.rerun()
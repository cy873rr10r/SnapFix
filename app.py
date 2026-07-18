"""
SnapFix — Self-Healing Support Knowledge Base
Streamlit entrypoint.
"""

import os

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from answer_generator import generate_answer
from contentstack_client import ContentstackClient, ContentstackConfig
from draft_generator import generate_draft
from ocr import extract_candidate_codes, extract_text

st.set_page_config(page_title="SnapFix", page_icon="🔁", layout="wide")


@st.cache_resource
def get_client():
    return ContentstackClient(ContentstackConfig())


client = get_client()

# ---------------- Sidebar ----------------

with st.sidebar:
    st.title("🔁 SnapFix")
    st.caption("Self-healing support knowledge base")

    st.divider()

    st.subheader("How to use")
    st.markdown(
        "1. Upload a photo of the error screen / label\n"
        "2. (Optional) type your question\n"
        "3. Click **Ask SnapFix**\n"
        "4. Get an instant grounded answer — or, if it's a gap, a draft article "
        "gets auto-generated\n"
        "5. Review drafts in the **Pending Review** tab: edit if needed, then "
        "Approve & Publish or Reject"
    )

    st.divider()

    st.subheader("Status")

    mistral_ok = bool(os.getenv("MISTRAL_API_KEY"))
    st.write(("🟢" if mistral_ok else "🔴") + " Mistral API")

    cs_configured = client.cfg.is_configured()
    if cs_configured:
        try:
            n = len(client.fetch_published_articles())
            st.write(f"🟢 Contentstack ({n} published articles)")
        except Exception as e:
            st.write("🔴 Contentstack (error)")
            st.caption(str(e)[:200])
    else:
        st.write("🔴 Contentstack (missing credentials)")

    st.caption(f"env: {client.cfg.environment} · region base: {client.cfg.cdn_base}")

    if st.button("Run connection test"):
        with st.spinner("Testing read + write access..."):
            results = client.test_connection()
        for k, v in results.items():
            st.write(f"**{k}**: {v}")

    st.divider()
    st.caption(
        "Delivery API only ever returns *published* entries — that's Contentstack's "
        "built-in governed-content guarantee, and it's what makes 'no match' mean "
        "something real."
    )

# ---------------- Main ----------------

ask_tab, review_tab = st.tabs(["Ask", "Pending Review"])

with ask_tab:
    st.header("Ask about a product issue")

    col1, col2 = st.columns([1, 1])

    with col1:
        uploaded = st.file_uploader("Upload a photo (error screen / label)", type=["png", "jpg", "jpeg"])
        question = st.text_input("Question (optional)", placeholder="e.g. how do I fix this?")
        submitted = st.button("Ask SnapFix", type="primary", disabled=uploaded is None)

        if uploaded is not None:
            st.image(uploaded, caption="Uploaded photo", use_container_width=True)

    with col2:
        if submitted and uploaded is not None:
            if not cs_configured:
                st.error("Contentstack isn't configured — fill in .env first.")
            else:
                with st.spinner("Reading image..."):
                    image_bytes = uploaded.getvalue()
                    ocr_text = extract_text(image_bytes)
                    candidate_codes = extract_candidate_codes(ocr_text)

                st.subheader("OCR result")
                st.code(ocr_text or "(no text detected)")
                if candidate_codes:
                    st.caption("Candidate codes: " + ", ".join(candidate_codes))

                with st.spinner("Searching Contentstack..."):
                    try:
                        articles = client.fetch_published_articles()
                    except Exception as e:
                        st.error(f"Contentstack read failed: {e}")
                        articles = []
                    match, score = client.find_match(ocr_text, articles)

                if match:
                    st.success(f"Matched article (score {score}/100)")
                    if not mistral_ok:
                        st.error("MISTRAL_API_KEY not set — can't generate the answer.")
                    else:
                        with st.spinner("Generating answer..."):
                            try:
                                answer = generate_answer(match, question, ocr_text)
                                st.markdown("### Answer")
                                st.write(answer)
                                st.info(
                                    f"📄 Source: **{match.get('title')}** "
                                    f"({match.get('product_code')} / {match.get('error_code')})"
                                )
                            except Exception as e:
                                st.error(f"Answer generation failed: {e}")
                else:
                    st.warning(f"No article found (best score {score}/100) — flagging this gap.")
                    if not mistral_ok:
                        st.error("MISTRAL_API_KEY not set — can't draft a new article.")
                    else:
                        with st.spinner("Auto-drafting a new article..."):
                            try:
                                draft = generate_draft(question, ocr_text, candidate_codes)
                                entry = client.create_draft_entry(
                                    title=draft["title"],
                                    body=draft["body"],
                                    product_code=draft["product_code"],
                                    error_code=draft["error_code"],
                                    version=1,
                                )
                                st.success(
                                    f"Draft created: **{draft['title']}** — sent to Pending Review "
                                    "for approval."
                                )
                                st.write(draft["body"])
                            except Exception as e:
                                st.error(f"Draft generation/push failed: {e}")

with review_tab:
    st.header("Pending Review")
    st.caption("Auto-drafted articles awaiting human approval before publish.")

    if not cs_configured:
        st.error("Contentstack isn't configured — fill in .env first.")
    else:
        if st.button("Refresh"):
            st.rerun()

        try:
            pending = client.fetch_pending_drafts()
        except Exception as e:
            st.error(f"Failed to fetch pending drafts: {e}")
            pending = []

        if not pending:
            st.info("No drafts pending review.")

        for entry in pending:
            uid = entry["uid"]
            with st.container(border=True):
                st.caption(f"uid: {uid}")

                title = st.text_input("Title", value=entry.get("title", ""), key=f"title_{uid}")
                cc1, cc2 = st.columns(2)
                with cc1:
                    product_code = st.text_input(
                        "Product code", value=entry.get("product_code", ""), key=f"pc_{uid}"
                    )
                with cc2:
                    error_code = st.text_input(
                        "Error code", value=entry.get("error_code", ""), key=f"ec_{uid}"
                    )
                body = st.text_area("Body", value=entry.get("body", ""), key=f"body_{uid}", height=220)

                c1, c2, c3 = st.columns(3)
                with c1:
                    if st.button("💾 Save changes", key=f"save_{uid}"):
                        try:
                            client.update_entry(uid, title, body, product_code, error_code)
                            st.success("Saved. Still pending review.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Save failed: {e}")
                with c2:
                    if st.button("✅ Approve & Publish", key=f"approve_{uid}"):
                        try:
                            client.update_entry(uid, title, body, product_code, error_code)
                            client.publish_entry(uid)
                            st.success("Saved and published.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Publish failed: {e}")
                with c3:
                    if st.button("❌ Reject", key=f"reject_{uid}"):
                        try:
                            client.delete_entry(uid)
                            st.warning("Rejected and deleted.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Delete failed: {e}")

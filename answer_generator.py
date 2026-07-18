"""
LLM (Mistral API) generation: turn a matched Contentstack article into a
natural-language answer, grounded strictly in that article.
"""

import os
import requests

MISTRAL_URL = "https://api.mistral.ai/v1/chat/completions"

SYSTEM_PROMPT = (
    "You are a customer support assistant. Answer only using the provided "
    "article. Do not invent steps, codes, or facts that aren't in it. "
    "If the article doesn't actually address the question, say so plainly "
    "instead of guessing.\n\n"
    "Structure your answer in your own words, in three parts:\n"
    "1. **Problem summary** — briefly explain what's causing this issue.\n"
    "2. **Troubleshooting steps** — the steps to resolve it, based on the article.\n"
    "3. **Solution summary** — a one- or two-sentence wrap-up of the fix.\n"
    "Keep it concise and actionable."
)


def _call_mistral(messages, temperature=0.2):
    api_key = os.getenv("MISTRAL_API_KEY", "")
    if not api_key:
        raise RuntimeError("MISTRAL_API_KEY not set")
    model = os.getenv("MISTRAL_MODEL", "mistral-small-latest")

    resp = requests.post(
        MISTRAL_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={"model": model, "messages": messages, "temperature": temperature},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def generate_answer(article: dict, question: str, ocr_text: str = "") -> str:
    context = (
        f"Title: {article.get('title', '')}\n"
        f"Product code: {article.get('product_code', '')}\n"
        f"Error code: {article.get('error_code', '')}\n"
        f"Body:\n{article.get('body', '')}"
    )
    user_prompt = (
        f"Article:\n{context}\n\n"
        f"OCR'd text from the customer's photo: {ocr_text or '(none)'}\n"
        f"Customer question: {question or '(no question typed, just the photo)'}\n\n"
        "Answer the customer's issue using only this article."
    )
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    return _call_mistral(messages, temperature=0.4)

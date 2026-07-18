"""
LLM (Mistral API) generation: no matching article found -> draft a new
support_article as structured JSON, then push it to Contentstack as an
unpublished entry via the Management API.
"""

import json
import os

import requests

from answer_generator import MISTRAL_URL

DRAFT_SYSTEM_PROMPT = (
    "You are drafting a new customer support knowledge-base article because "
    "no existing article covers this issue. This is a DRAFT for a human "
    "reviewer, not a confirmed answer — write it as a genuinely useful "
    "troubleshooting article, but do not claim certainty you don't have. "
    "Output ONLY a JSON object with exactly these keys: "
    '"title" (string), "body" (string, plain text troubleshooting steps), '
    '"product_code" (string), "error_code" (string). '
    "Infer product_code/error_code from the OCR text/question as best you "
    "can; if truly unknown, use an empty string."
)


def _call_mistral_json(messages):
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
        json={
            "model": model,
            "messages": messages,
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def generate_draft(question: str, ocr_text: str, candidate_codes=None) -> dict:
    """Returns a dict with title/body/product_code/error_code, ready to push
    via ContentstackClient.create_draft_entry."""
    user_prompt = (
        f"OCR'd text from the customer's photo: {ocr_text or '(none)'}\n"
        f"Candidate codes spotted in the image: {', '.join(candidate_codes or []) or '(none)'}\n"
        f"Customer question: {question or '(no question typed, just the photo)'}\n\n"
        "Draft the article now as JSON."
    )
    messages = [
        {"role": "system", "content": DRAFT_SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    raw = _call_mistral_json(messages)
    data = json.loads(raw)
    return {
        "title": data.get("title", "Untitled draft"),
        "body": data.get("body", ""),
        "product_code": data.get("product_code", ""),
        "error_code": data.get("error_code", ""),
    }

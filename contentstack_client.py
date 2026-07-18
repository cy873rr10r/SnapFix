"""
Contentstack client: Delivery API (read published entries) + Management API
(create draft entries, publish, delete). Real API integration — no stubs.
"""

import os
import requests
from rapidfuzz import fuzz

REGION_HOSTS = {
    "NA": {"cdn": "cdn.contentstack.io", "api": "api.contentstack.io"},
    "EU": {"cdn": "eu-cdn.contentstack.com", "api": "eu-api.contentstack.com"},
    "AZURE_NA": {"cdn": "azure-na-cdn.contentstack.com", "api": "azure-na-api.contentstack.com"},
    "AZURE_EU": {"cdn": "azure-eu-cdn.contentstack.com", "api": "azure-eu-api.contentstack.com"},
}

MATCH_THRESHOLD = 80  # rapidfuzz partial_ratio cutoff for "good enough" code match


class ContentstackConfig:
    def __init__(self):
        self.api_key = os.getenv("CONTENTSTACK_API_KEY", "")
        self.delivery_token = os.getenv("CONTENTSTACK_DELIVERY_TOKEN", "")
        self.management_token = os.getenv("CONTENTSTACK_MANAGEMENT_TOKEN", "")
        self.environment = os.getenv("CONTENTSTACK_ENVIRONMENT", "development")
        self.content_type = os.getenv("CONTENTSTACK_CONTENT_TYPE", "support_article")
        self.locale = os.getenv("CONTENTSTACK_LOCALE", "en-us")
        region = os.getenv("CONTENTSTACK_REGION", "NA").upper() or "NA"
        hosts = REGION_HOSTS.get(region, REGION_HOSTS["NA"])
        self.cdn_base = f"https://{hosts['cdn']}/v3"
        self.api_base = f"https://{hosts['api']}/v3"

    def is_configured(self):
        return bool(self.api_key and self.delivery_token and self.management_token)


class ContentstackClient:
    def __init__(self, config: ContentstackConfig = None):
        self.cfg = config or ContentstackConfig()

    # ---------- headers ----------

    def _delivery_headers(self):
        return {
            "api_key": self.cfg.api_key,
            "access_token": self.cfg.delivery_token,
            "Content-Type": "application/json",
        }

    def _management_headers(self):
        return {
            "api_key": self.cfg.api_key,
            "authorization": self.cfg.management_token,
            "Content-Type": "application/json",
        }

    # ---------- Delivery API (published only, read-only) ----------

    def fetch_published_articles(self):
        """Returns published support_article entries. Delivery API only ever
        serves published content — this is the built-in 'governed content' guarantee."""
        url = f"{self.cfg.cdn_base}/content_types/{self.cfg.content_type}/entries"
        params = {"environment": self.cfg.environment}
        resp = requests.get(url, headers=self._delivery_headers(), params=params, timeout=15)
        resp.raise_for_status()
        return resp.json().get("entries", [])

    # ---------- Management API (all entries incl. drafts, write) ----------

    def fetch_all_entries(self):
        """All entries regardless of publish status, via Management API."""
        url = f"{self.cfg.api_base}/content_types/{self.cfg.content_type}/entries"
        params = {"include_publish_details": "true"}
        resp = requests.get(url, headers=self._management_headers(), params=params, timeout=15)
        resp.raise_for_status()
        return resp.json().get("entries", [])

    def _environment_uid(self):
        """publish_details entries key environments by UID, not name — resolve
        the configured environment name to its UID once per client instance."""
        if getattr(self, "_env_uid_cache", None) is None:
            url = f"{self.cfg.api_base}/environments/{self.cfg.environment}"
            resp = requests.get(url, headers=self._management_headers(), timeout=15)
            resp.raise_for_status()
            self._env_uid_cache = resp.json()["environment"]["uid"]
        return self._env_uid_cache

    def fetch_pending_drafts(self):
        """Entries that exist but have no publish_details for the configured
        environment — i.e. unpublished drafts awaiting review."""
        env_uid = self._environment_uid()
        entries = self.fetch_all_entries()
        pending = []
        for e in entries:
            publish_details = e.get("publish_details") or []
            published_envs = {p.get("environment") for p in publish_details}
            if env_uid not in published_envs:
                pending.append(e)
        return pending

    def create_draft_entry(self, title, body, product_code, error_code, version=1):
        """Creates a new entry via Management API. Entries are unpublished
        (draft) by default until publish_entry() is called."""
        url = f"{self.cfg.api_base}/content_types/{self.cfg.content_type}/entries"
        payload = {
            "entry": {
                "title": title,
                "body": body,
                "product_code": product_code,
                "error_code": error_code,
                "version": version,
            }
        }
        resp = requests.post(url, headers=self._management_headers(), json=payload, timeout=15)
        resp.raise_for_status()
        return resp.json().get("entry")

    def update_entry(self, entry_uid, title, body, product_code, error_code, version=1):
        """Overwrites entry fields via Management API — used to let a human
        reviewer correct a draft before approving it."""
        url = f"{self.cfg.api_base}/content_types/{self.cfg.content_type}/entries/{entry_uid}"
        payload = {
            "entry": {
                "title": title,
                "body": body,
                "product_code": product_code,
                "error_code": error_code,
                "version": version,
            }
        }
        resp = requests.put(url, headers=self._management_headers(), json=payload, timeout=15)
        resp.raise_for_status()
        return resp.json().get("entry")

    def publish_entry(self, entry_uid):
        url = f"{self.cfg.api_base}/content_types/{self.cfg.content_type}/entries/{entry_uid}/publish"
        payload = {
            "entry": {
                "environments": [self.cfg.environment],
                "locales": [self.cfg.locale],
            }
        }
        resp = requests.post(url, headers=self._management_headers(), json=payload, timeout=15)
        resp.raise_for_status()
        return resp.json()

    def delete_entry(self, entry_uid):
        url = f"{self.cfg.api_base}/content_types/{self.cfg.content_type}/entries/{entry_uid}"
        resp = requests.delete(url, headers=self._management_headers(), timeout=15)
        resp.raise_for_status()
        return resp.json()

    # ---------- matching ----------

    def find_match(self, ocr_text, articles=None, threshold=MATCH_THRESHOLD):
        """Fuzzy-match OCR'd text against product_code/error_code of published
        articles. Returns (best_article, score) or (None, 0) if nothing clears
        the threshold. The code is the reliable identifier, so this stays
        simple rather than reaching for semantic search."""
        if articles is None:
            articles = self.fetch_published_articles()
        if not ocr_text or not articles:
            return None, 0

        text = ocr_text.lower()
        best_article, best_score = None, 0
        for article in articles:
            product_code = article.get("product_code", "")
            error_code = article.get("error_code", "")
            field_scores = [
                fuzz.partial_ratio(code.lower(), text)
                for code in (product_code, error_code)
                if code
            ]
            if not field_scores:
                continue
            # Require every present field to match, not just the best one —
            # otherwise articles sharing a product_code (but a different
            # error_code) can win purely off that shared field.
            score = min(field_scores)
            if score > best_score:
                best_score = score
                best_article = article

        if best_score >= threshold:
            return best_article, best_score
        return None, best_score

    # ---------- connection test ----------

    def test_connection(self):
        """Read + write smoke test: fetch published entries, create a throwaway
        draft, then delete it. Used to validate credentials before the demo."""
        results = {}
        try:
            articles = self.fetch_published_articles()
            results["read_delivery_api"] = f"OK ({len(articles)} published entries)"
        except Exception as e:
            results["read_delivery_api"] = f"FAILED: {e}"

        try:
            entry = self.create_draft_entry(
                title="__echostack_connection_test__",
                body="temporary entry created by test_connection(), safe to ignore",
                product_code="TEST-000",
                error_code="TEST-000",
                version=0,
            )
            uid = entry["uid"]
            results["write_management_api"] = f"OK (created {uid})"
            self.delete_entry(uid)
            results["cleanup"] = "OK (deleted test entry)"
        except Exception as e:
            results["write_management_api"] = f"FAILED: {e}"

        return results


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()

    cfg = ContentstackConfig()
    if not cfg.is_configured():
        print("Missing credentials. Fill in .env (copy from .env.example) first.")
        raise SystemExit(1)

    client = ContentstackClient(cfg)
    print(f"Testing against {cfg.cdn_base} / {cfg.api_base} (env={cfg.environment})\n")
    for key, val in client.test_connection().items():
        print(f"  {key}: {val}")

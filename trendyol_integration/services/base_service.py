import json
import logging
import time
from urllib.parse import urljoin

import requests
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class TrendyolBaseService:
    def __init__(self, env, api_model):
        self.env = env
        self.api_model = api_model
        self.config = api_model._get_required_config()

    def _headers(self):
        return {
            "Content-Type": "application/json",
            "User-Agent": f"{self.config['supplier_id']} - SelfIntegration",
        }

    def _url(self, endpoint):
        base_url = self.config["base_url"].rstrip("/") + "/"
        return urljoin(base_url, endpoint.lstrip("/"))

    def _order_url(self, endpoint):
        base_url = self.config["order_base_url"].rstrip("/") + "/"
        return urljoin(base_url, endpoint.lstrip("/"))

    def _batch_url(self, endpoint):
        base_url = self.config.get("batch_base_url", "https://apigw.trendyol.com/integration/ecgw/v1/").rstrip("/") + "/"
        return urljoin(base_url, endpoint.lstrip("/"))

    def _request(self, method, endpoint, payload=None, params=None, retries=3, use_order_base=False, use_batch_base=False):
        if use_batch_base:
            url = self._batch_url(endpoint)
        elif use_order_base:
            url = self._order_url(endpoint)
        else:
            url = self._url(endpoint)
        auth = (self.config["api_key"], self.config["api_secret"])

        for attempt in range(retries):
            try:
                response = requests.request(
                    method=method,
                    url=url,
                    headers=self._headers(),
                    auth=auth,
                    json=payload,
                    params=params,
                    timeout=30,
                )

                if response.status_code == 401:
                    self.api_model._log("api", "error", "Trendyol auth failed (401)", payload=payload, response=response.text)
                    raise UserError("Authentication failed (401). Check Trendyol API Key / API Secret.") from None

                if response.status_code == 403:
                    content_type = (response.headers.get("Content-Type") or "").lower()
                    body = (response.text or "")[:500]
                    self.api_model._log("api", "error", "Trendyol access denied (403)", payload=payload, response=body)
                    if "text/html" in content_type or "cloudflare" in body.lower() or "blocked" in body.lower():
                        raise UserError(
                            "Access denied (403). Request is blocked before Trendyol API (likely Cloudflare/WAF or IP restriction). "
                            "Ask Trendyol support to whitelist your server IP and verify API service permissions."
                        ) from None
                    raise UserError("Access denied (403). Verify Supplier ID and Trendyol integration permissions.") from None

                if response.status_code >= 400:
                    body = (response.text or "")[:500]
                    self.api_model._log(
                        "api",
                        "error",
                        f"Trendyol request failed (HTTP {response.status_code})",
                        payload=payload,
                        response=body,
                    )
                    if response.status_code == 429:
                        raise UserError("Trendyol rate limit reached (429). Please retry shortly.") from None
                    raise UserError(f"Trendyol request failed with HTTP {response.status_code}. Check Trendyol logs.") from None

                if response.status_code in (429, 500, 502, 503, 504):
                    if attempt < retries - 1:
                        delay = 2 ** attempt
                        time.sleep(delay)
                        continue

                if not response.text:
                    return {}
                return response.json()
            except requests.RequestException as exc:
                if attempt >= retries - 1:
                    self.api_model._log(
                        "api",
                        "error",
                        f"Trendyol request failed: {exc}",
                        payload=payload,
                        response=getattr(exc.response, "text", ""),
                    )
                    if isinstance(exc, requests.HTTPError) and exc.response is not None:
                        status_code = exc.response.status_code
                        if status_code == 429:
                            raise UserError("Trendyol rate limit reached (429). Please retry shortly.") from None
                        raise UserError(f"Trendyol request failed with HTTP {status_code}. Check logs for details.") from None
                    raise UserError(f"Trendyol request failed: {exc}") from None
                time.sleep(2 ** attempt)

    @staticmethod
    def _to_json(data):
        return json.dumps(data, ensure_ascii=True)

    @staticmethod
    def _extract_batch_id(response):
        if not isinstance(response, dict):
            return None
        for key in ("batchRequestId", "batchId", "id"):
            value = response.get(key)
            if value:
                return str(value)
        return None

    def _create_export_batch(self, batch_type, request_payload, response_payload):
        if "trendyol.export.batch" not in self.env:
            return
        batch_id = self._extract_batch_id(response_payload)
        if not batch_id:
            return
        self.env["trendyol.export.batch"].sudo().create(
            [{
                "name": batch_id,
                "state": "sent",
                "batch_type": batch_type,
                "request_payload": self._to_json(request_payload),
                "response_payload": self._to_json(response_payload),
            }]
        )

from urllib.parse import urljoin

import requests

from odoo import _, fields, models
from odoo.exceptions import UserError


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    trendyol_api_key = fields.Char(string="Trendyol API Key", config_parameter="trendyol_integration.api_key")
    trendyol_api_secret = fields.Char(string="Trendyol API Secret", config_parameter="trendyol_integration.api_secret")
    trendyol_supplier_id = fields.Char(string="Trendyol Supplier ID", config_parameter="trendyol_integration.supplier_id")
    trendyol_base_url = fields.Char(
        string="Trendyol Base URL",
        config_parameter="trendyol_integration.base_url",
        default="https://api.trendyol.com/sapigw/",
    )
    trendyol_order_base_url = fields.Char(
        string="Trendyol Order Base URL",
        config_parameter="trendyol_integration.order_base_url",
        default="https://apigw.trendyol.com/integration/order/",
    )
    trendyol_batch_base_url = fields.Char(
        string="Trendyol Batch Base URL",
        config_parameter="trendyol_integration.batch_base_url",
        default="https://apigw.trendyol.com/integration/ecgw/v1/",
    )
    trendyol_order_lookback_hours = fields.Integer(
        string="Order Pull Lookback (Hours)",
        config_parameter="trendyol_integration.order_lookback_hours",
        default=24,
    )

    def _log_trendyol_connection_test(self, level, message, payload=None, response=None):
        if "trendyol.sync.log" not in self.env:
            return
        log_model = self.env["trendyol.sync.log"].sudo()
        log_model.create(
            [{
                "name": "Connection Test",
                "operation": "api",
                "level": level,
                "message": message,
                "payload": payload,
                "response": response,
            }]
        )

    def action_trendyol_test_connection(self):
        self.ensure_one()

        api_key = self.trendyol_api_key
        api_secret = self.trendyol_api_secret
        supplier_id = self.trendyol_supplier_id
        order_base_url = (self.trendyol_order_base_url or "https://apigw.trendyol.com/integration/order/").rstrip("/") + "/"

        if not api_key or not api_secret or not supplier_id:
            raise UserError(_("Please fill API Key, API Secret and Supplier ID before testing connection."))

        endpoint = f"sellers/{supplier_id}/orders"
        url = urljoin(order_base_url, endpoint)
        headers = {
            "Content-Type": "application/json",
            "User-Agent": f"{supplier_id} - SelfIntegration",
        }

        try:
            response = requests.get(
                url,
                headers=headers,
                auth=(api_key, api_secret),
                params={"page": 0, "size": 1},
                timeout=20,
            )
        except requests.RequestException as exc:
            self._log_trendyol_connection_test(
                "error",
                "Connection test request exception",
                payload=f"URL: {url}",
                response=str(exc),
            )
            raise UserError(_("Connection test failed: %s") % str(exc)) from exc

        content_type = response.headers.get("Content-Type", "")
        short_body = (response.text or "")[:500]

        if response.status_code == 401:
            self._log_trendyol_connection_test(
                "error",
                "Authentication failed (401)",
                payload=f"URL: {url}",
                response=short_body,
            )
            raise UserError(_("Authentication failed (401). Check API Key/API Secret."))
        if response.status_code == 429:
            self._log_trendyol_connection_test(
                "warning",
                "Rate limit reached (429)",
                payload=f"URL: {url}",
                response=short_body,
            )
            raise UserError(_("Rate limit reached (429). Try again shortly."))
        if response.status_code == 403:
            html_like = "text/html" in content_type.lower() or "<!doctype html" in short_body.lower()
            if html_like:
                message = _(
                    "Access denied (403). Trendyol API returned an HTML page instead of JSON. "
                    "This usually means firewall/WAF blocking (e.g. Cloudflare), missing API service authorization, "
                    "or IP restriction. Verify Supplier ID + API permissions in Trendyol panel."
                )
            else:
                message = _("Access denied (403). Check supplier permissions and API service authorizations in Trendyol.")
            self._log_trendyol_connection_test(
                "error",
                "Connection denied (403)",
                payload=f"URL: {url} | Content-Type: {content_type}",
                response=short_body,
            )
            raise UserError(message)
        if response.status_code >= 400:
            self._log_trendyol_connection_test(
                "error",
                f"Connection failed ({response.status_code})",
                payload=f"URL: {url} | Content-Type: {content_type}",
                response=short_body,
            )
            raise UserError(_("Connection failed (%s): %s") % (response.status_code, response.text[:300]))

        self._log_trendyol_connection_test(
            "info",
            "Connection test successful",
            payload=f"URL: {url}",
            response=f"HTTP {response.status_code}",
        )

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Trendyol Connection"),
                "message": _("Connection successful."),
                "type": "success",
                "sticky": False,
            },
        }

import json
import logging
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..services.base_service import TrendyolBaseService
from ..services.order_service import TrendyolOrderService
from ..services.product_service import TrendyolProductService
from ..services.stock_service import TrendyolStockService

_logger = logging.getLogger(__name__)


class TrendyolAPI(models.Model):
    _name = "trendyol.api"
    _description = "Trendyol API Proxy"

    @api.model
    def _get_required_config(self):
        icp = self.env["ir.config_parameter"].sudo()
        get_param = getattr(icp, "get_param")
        values = {
            "api_key": get_param("trendyol_integration.api_key"),
            "api_secret": get_param("trendyol_integration.api_secret"),
            "supplier_id": get_param("trendyol_integration.supplier_id"),
            "base_url": get_param("trendyol_integration.base_url") or "https://api.trendyol.com/sapigw/",
            "order_base_url": get_param("trendyol_integration.order_base_url") or "https://apigw.trendyol.com/integration/order/",
            "batch_base_url": get_param("trendyol_integration.batch_base_url") or "https://apigw.trendyol.com/integration/ecgw/v1/",
        }
        if not values["api_key"] or not values["api_secret"] or not values["supplier_id"]:
            raise UserError("Trendyol config is missing. Set API Key, API Secret and Supplier ID in Settings.")
        return values

    @api.model
    def _log(self, operation, level, message, payload=None, response=None):
        if isinstance(payload, (dict, list)):
            payload = json.dumps(payload, ensure_ascii=True)
        if isinstance(response, (dict, list)):
            response = json.dumps(response, ensure_ascii=True)
        self.env["trendyol.sync.log"].sudo().create(
            [{
                "name": message[:128],
                "operation": operation,
                "level": level,
                "message": message,
                "payload": payload,
                "response": response,
            }]
        )

    @api.model
    def _service(self):
        return TrendyolBaseService(self.env, self)

    @api.model
    def action_test_connection(self):
        supplier_id = self._get_required_config()["supplier_id"]
        response = self._service()._request(
            "GET",
            f"sellers/{supplier_id}/orders",
            params={"page": 0, "size": 1},
            use_order_base=True,
        )
        self._log("api", "info", "Connection test completed", response=response)
        return response

    @api.model
    def api_get_orders(self, status=None, size=200, page=0, start_date=None, end_date=None):
        supplier_id = self._get_required_config()["supplier_id"]
        end_date = end_date or int(fields.Datetime.now().timestamp() * 1000)
        start_date = start_date or int((fields.Datetime.now() - timedelta(days=10)).timestamp() * 1000)
        params = {
            "page": page,
            "size": size,
            "startDate": start_date,
            "endDate": end_date,
            "orderByField": "CreatedDate",
            "orderByDirection": "DESC",
        }
        if status:
            params["status"] = status
        return self._service()._request("GET", f"suppliers/{supplier_id}/orders", params=params)

    @api.model
    def api_get_cancelled_orders(self, size=150, page=0):
        return self.api_get_orders(status="Cancelled", size=size, page=page)

    @api.model
    def api_get_claims(self, claim_item_status="Accepted", size=200, page=0):
        supplier_id = self._get_required_config()["supplier_id"]
        return self._service()._request(
            "GET",
            f"suppliers/{supplier_id}/claims",
            params={"claimItemStatus": claim_item_status, "size": size, "page": page},
        )

    @api.model
    def api_get_questions(self, size=50):
        supplier_id = self._get_required_config()["supplier_id"]
        end_ts = int(fields.Datetime.now().timestamp() * 1000)
        start_ts = end_ts - 864000000
        return self._service()._request(
            "GET",
            f"suppliers/{supplier_id}/questions/filter",
            params={"startDate": start_ts, "endDate": end_ts, "size": size, "orderByDirection": "DESC"},
        )

    @api.model
    def api_get_order(self, order_number):
        supplier_id = self._get_required_config()["supplier_id"]
        return self._service()._request("GET", f"suppliers/{supplier_id}/orders", params={"orderNumber": order_number})

    @api.model
    def api_get_categories(self):
        return self._service()._request("GET", "product-categories")

    @api.model
    def api_get_category_attributes(self, platform_category_code):
        return self._service()._request("GET", f"product-categories/{platform_category_code}/attributes")

    @api.model
    def api_update_tracking_number(self, shipment_package_id, tracking_number):
        supplier_id = self._get_required_config()["supplier_id"]
        payload = {"trackingNumber": tracking_number}
        return self._service()._request(
            "PUT",
            f"suppliers/{supplier_id}/{shipment_package_id}/update-tracking-number",
            payload=payload,
        )

    @api.model
    def api_process_alternative_delivery(self, shipment_package_id, product_key, phone):
        supplier_id = self._get_required_config()["supplier_id"]
        payload = {
            "isPhoneNumber": True,
            "trackingInfo": phone,
            "params": {"digitalCode": product_key},
        }
        return self._service()._request(
            "PUT",
            f"suppliers/{supplier_id}/shipment-packages/{shipment_package_id}/alternative-delivery",
            payload=payload,
        )

    @api.model
    def api_update_package(self, package_id, status, params=None):
        supplier_id = self._get_required_config()["supplier_id"]
        payload = {"status": status, "params": params or {}}
        return self._service()._request("PUT", f"suppliers/{supplier_id}/shipment-packages/{package_id}", payload=payload)

    @api.model
    def api_add_products(self, items):
        supplier_id = self._get_required_config()["supplier_id"]
        return self._service()._request("POST", f"suppliers/{supplier_id}/v2/products", payload={"items": items})

    @api.model
    def api_update_products(self, items):
        supplier_id = self._get_required_config()["supplier_id"]
        return self._service()._request("PUT", f"suppliers/{supplier_id}/v2/products", payload={"items": items})

    @api.model
    def api_update_price_and_inventory(self, items):
        supplier_id = self._get_required_config()["supplier_id"]
        return self._service()._request(
            "POST",
            f"suppliers/{supplier_id}/products/price-and-inventory",
            payload={"items": items},
        )

    @api.model
    def api_answer_question(self, question_id, text):
        supplier_id = self._get_required_config()["supplier_id"]
        return self._service()._request("POST", f"suppliers/{supplier_id}/questions/{question_id}/answers", payload={"text": text})

    @api.model
    def api_get_batch_log(self, batch_request_id):
        supplier_id = self._get_required_config()["supplier_id"]
        return self._service()._request("GET", f"suppliers/{supplier_id}/products/batch-requests/{batch_request_id}")

    @api.model
    def api_get_brands(self, size=15, page=1):
        return self._service()._request("GET", "brands", params={"size": size, "page": page})

    @api.model
    def api_search_brand(self, name):
        return self._service()._request("GET", "brands/by-name", params={"name": name})

    @api.model
    def api_get_cargo_providers(self):
        return self._service()._request("GET", "shipment-providers")

    @api.model
    def api_check_batch_status(self, batch_id):
        supplier_id = self._get_required_config()["supplier_id"]
        return self._service()._request(
            "GET",
            f"{supplier_id}/check-status",
            params={"batchId": batch_id},
            use_batch_base=True,
        )

    @api.model
    def action_sync_products(self):
        result = TrendyolProductService(self.env, self).sync_products()
        self._log("product", "info", "Product sync completed", response=result)
        return result

    @api.model
    def action_sync_stocks(self):
        result = TrendyolStockService(self.env, self).sync_stocks_to_trendyol()
        self._log("stock", "info", "Stock push sync completed", response=result)
        return result

    @api.model
    def action_pull_stocks(self):
        result = TrendyolStockService(self.env, self).pull_stocks_from_trendyol()
        self._log("stock", "info", "Stock pull sync completed", response=result)
        return result

    @api.model
    def action_pull_orders(self):
        result = TrendyolOrderService(self.env, self).pull_orders()
        self._log("order", "info", "Order pull completed", response=result)
        return result

    @api.model
    def action_push_order_statuses(self):
        result = TrendyolOrderService(self.env, self).push_order_statuses()
        self._log("status", "info", "Order status push completed", response=result)
        return result

    @api.model
    def _cron_sync_products(self):
        return self.action_sync_products()

    @api.model
    def _cron_sync_stocks(self):
        return self.action_sync_stocks()

    @api.model
    def _cron_pull_orders(self):
        return self.action_pull_orders()

    @api.model
    def _cron_push_order_statuses(self):
        return self.action_push_order_statuses()

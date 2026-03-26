import json
import logging

from odoo import api, models
from odoo.exceptions import UserError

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
        values = {
            "api_key": icp.get_param("trendyol_integration.api_key"),
            "api_secret": icp.get_param("trendyol_integration.api_secret"),
            "supplier_id": icp.get_param("trendyol_integration.supplier_id"),
            "base_url": icp.get_param("trendyol_integration.base_url") or "https://api.trendyol.com/sapigw/",
            "order_base_url": icp.get_param("trendyol_integration.order_base_url") or "https://apigw.trendyol.com/integration/order/",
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
            {
                "name": message[:128],
                "operation": operation,
                "level": level,
                "message": message,
                "payload": payload,
                "response": response,
            }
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

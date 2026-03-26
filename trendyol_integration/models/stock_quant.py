from odoo import api, models


class StockQuant(models.Model):
    _inherit = "stock.quant"

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._trigger_trendyol_stock_sync()
        return records

    def write(self, vals):
        result = super().write(vals)
        tracked = {"quantity", "inventory_quantity", "reserved_quantity"}
        if tracked.intersection(vals.keys()):
            self._trigger_trendyol_stock_sync()
        return result

    def _trigger_trendyol_stock_sync(self):
        products = self.mapped("product_id").filtered("barcode")
        if not products:
            return
        self.env["trendyol.api"].action_sync_stocks()

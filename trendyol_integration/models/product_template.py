from odoo import _, fields, models

from ..services.product_service import TrendyolProductService


class ProductTemplate(models.Model):
    _inherit = "product.template"

    trendyol_product_code = fields.Char(string="Trendyol Product Code", copy=False)
    trendyol_last_sync = fields.Datetime(string="Trendyol Last Sync", copy=False)

    def _get_syncable_variants(self):
        return self.env["product.product"].search(
            [
                ("product_tmpl_id", "in", self.ids),
                ("active", "=", True),
                ("sale_ok", "=", True),
                ("default_code", "!=", False),
                ("barcode", "!=", False),
            ]
        )

    def action_sync_to_trendyol(self):
        products = self._get_syncable_variants()
        if not products:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Trendyol"),
                    "message": _("No syncable variants found. Fill SKU and Barcode, and ensure product is saleable."),
                    "type": "warning",
                    "sticky": False,
                },
            }

        api_model = self.env["trendyol.api"]
        result = TrendyolProductService(self.env, api_model).sync_products(products=products)
        getattr(api_model, "_log")("product", "info", "Manual product sync completed", response=result)

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Trendyol"),
                "message": _("%s product variants sent to Trendyol.") % result.get("synced", 0),
                "type": "success",
                "sticky": False,
            },
        }


class ProductProduct(models.Model):
    _inherit = "product.product"

    def action_sync_to_trendyol(self):
        products = self.filtered(lambda p: p.active and p.sale_ok and p.default_code and p.barcode)
        if not products:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Trendyol"),
                    "message": _("No syncable products found. Fill SKU and Barcode, and ensure product is saleable."),
                    "type": "warning",
                    "sticky": False,
                },
            }

        api_model = self.env["trendyol.api"]
        result = TrendyolProductService(self.env, api_model).sync_products(products=products)
        getattr(api_model, "_log")("product", "info", "Manual variant sync completed", response=result)

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Trendyol"),
                "message": _("%s products sent to Trendyol.") % result.get("synced", 0),
                "type": "success",
                "sticky": False,
            },
        }

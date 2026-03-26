from odoo import _, fields, models

from ..services.product_service import TrendyolProductService


class ProductTemplate(models.Model):
    _inherit = "product.template"

    trendyol_product_code = fields.Char(string="Trendyol Urun Kodu", copy=False)
    trendyol_last_sync = fields.Datetime(string="Son Trendyol Senkronizasyonu", copy=False)
    trendyol_barcode = fields.Char(
        string="Trendyol Barkod",
        related="product_variant_id.trendyol_barcode",
        readonly=False,
        store=False,
    )

    def _get_syncable_variants(self):
        return self.env["product.product"].search(
            [
                ("product_tmpl_id", "in", self.ids),
                ("active", "=", True),
                ("sale_ok", "=", True),
                "|",
                ("barcode", "!=", False),
                ("trendyol_barcode", "!=", False),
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
                    "message": _(
                        "Senkronize edilebilir varyant bulunamadi. Barkod veya Trendyol Barkod alanini doldurun ve urunun satisa acik oldugundan emin olun."
                    ),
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
                "message": _("%s urun varyanti Trendyol'a gonderildi.") % result.get("synced", 0),
                "type": "success",
                "sticky": False,
            },
        }


class ProductProduct(models.Model):
    _inherit = "product.product"

    trendyol_barcode = fields.Char(string="Trendyol Barkod")

    def action_sync_to_trendyol(self):
        products = self.filtered(lambda p: p.active and p.sale_ok and (p.barcode or p.trendyol_barcode))
        if not products:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Trendyol"),
                    "message": _(
                        "Senkronize edilebilir urun bulunamadi. Barkod veya Trendyol Barkod alanini doldurun ve urunun satisa acik oldugundan emin olun."
                    ),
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
                "message": _("%s urun Trendyol'a gonderildi.") % result.get("synced", 0),
                "type": "success",
                "sticky": False,
            },
        }

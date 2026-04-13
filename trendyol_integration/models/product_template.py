from odoo import _, api, fields, models

from ..services.product_service import TrendyolProductService


class ProductTemplate(models.Model):
    _inherit = "product.template"

    trendyol_product_code = fields.Char(string="Trendyol Urun Kodu", copy=False)
    trendyol_last_sync = fields.Datetime(string="Son Trendyol Senkronizasyonu", copy=False)

    def _get_syncable_variants(self):
        return self.env["product.product"].search(
            [
                ("product_tmpl_id", "in", self.ids),
                ("active", "=", True),
                ("sale_ok", "=", True),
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
                    "message": _(
                        "Senkronize edilebilir varyant bulunamadi. Urunun satisa acik oldugundan emin olun."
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

    def _generate_barcode(self):
        sequence_model = self.env["ir.sequence"]
        return getattr(sequence_model, "next_by_code")("trendyol.integration.barcode")

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for record in records.filtered(lambda r: not r.barcode):
            record.write({"barcode": record._generate_barcode()})
        return records

    def action_sync_to_trendyol(self):
        products = self.filtered(lambda p: p.active and p.sale_ok)
        for product in products.filtered(lambda p: not p.barcode):
            product.write({"barcode": product._generate_barcode()})
        if not products:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Trendyol"),
                    "message": _(
                        "Senkronize edilebilir urun bulunamadi. Urunun satisa acik oldugundan emin olun."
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

from odoo import _, fields, models

from ..services.product_service import TrendyolProductService


class ProductTemplate(models.Model):
    _inherit = "product.template"

    trendyol_product_code = fields.Char(string="Trendyol Urun Kodu", copy=False)
    trendyol_last_sync = fields.Datetime(string="Son Trendyol Senkronizasyonu", copy=False)
    trendyol_barcode = fields.Char(string="Trendyol Barkod")
    trendyol_category_id = fields.Char(string="Trendyol Kategori ID")
    trendyol_brand_id = fields.Char(string="Trendyol Marka ID")
    trendyol_model_code = fields.Char(string="Trendyol Model Kodu")
    trendyol_description = fields.Text(string="Trendyol Aciklama")
    trendyol_images_json = fields.Text(string="Trendyol Gorseller (JSON)")
    trendyol_attributes_json = fields.Text(string="Trendyol Ozellikler (JSON)")
    trendyol_dimensional_weight = fields.Float(string="Trendyol Desi", default=1.0)
    trendyol_currency_type = fields.Char(string="Trendyol Para Birimi", default="TRY")
    trendyol_vat_rate = fields.Integer(string="Trendyol KDV Orani", default=20)

    def _get_syncable_variants(self):
        return self.env["product.product"].search(
            [
                ("product_tmpl_id", "in", self.ids),
                ("active", "=", True),
                ("sale_ok", "=", True),
                "|",
                ("barcode", "!=", False),
                ("product_tmpl_id.trendyol_barcode", "!=", False),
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

    trendyol_barcode = fields.Char(string="Trendyol Barkod", related="product_tmpl_id.trendyol_barcode", readonly=False)
    trendyol_category_id = fields.Char(string="Trendyol Kategori ID", related="product_tmpl_id.trendyol_category_id", readonly=False)
    trendyol_brand_id = fields.Char(string="Trendyol Marka ID", related="product_tmpl_id.trendyol_brand_id", readonly=False)
    trendyol_model_code = fields.Char(string="Trendyol Model Kodu", related="product_tmpl_id.trendyol_model_code", readonly=False)
    trendyol_description = fields.Text(string="Trendyol Aciklama", related="product_tmpl_id.trendyol_description", readonly=False)
    trendyol_images_json = fields.Text(
        string="Trendyol Gorseller (JSON)", related="product_tmpl_id.trendyol_images_json", readonly=False
    )
    trendyol_attributes_json = fields.Text(
        string="Trendyol Ozellikler (JSON)", related="product_tmpl_id.trendyol_attributes_json", readonly=False
    )
    trendyol_dimensional_weight = fields.Float(
        string="Trendyol Desi", related="product_tmpl_id.trendyol_dimensional_weight", readonly=False
    )
    trendyol_currency_type = fields.Char(
        string="Trendyol Para Birimi", related="product_tmpl_id.trendyol_currency_type", readonly=False
    )
    trendyol_vat_rate = fields.Integer(string="Trendyol KDV Orani", related="product_tmpl_id.trendyol_vat_rate", readonly=False)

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

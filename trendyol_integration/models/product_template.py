from odoo import _, fields, models

from ..services.product_service import TrendyolProductService


class ProductTemplate(models.Model):
    _inherit = "product.template"

    trendyol_product_code = fields.Char(string="Trendyol Urun Kodu", copy=False)
    trendyol_last_sync = fields.Datetime(string="Son Trendyol Senkronizasyonu", copy=False)
    trendyol_sku = fields.Char(string="Trendyol Stok Kodu", related="product_variant_id.trendyol_sku", readonly=False)
    trendyol_barcode = fields.Char(string="Trendyol Barkod", related="product_variant_id.trendyol_barcode", readonly=False)
    trendyol_title = fields.Char(string="Trendyol Basligi", related="product_variant_id.trendyol_title", readonly=False)
    trendyol_sale_price = fields.Float(
        string="Trendyol Satis Fiyati",
        digits="Product Price",
        related="product_variant_id.trendyol_sale_price",
        readonly=False,
    )
    trendyol_list_price = fields.Float(
        string="Trendyol Liste Fiyati",
        digits="Product Price",
        related="product_variant_id.trendyol_list_price",
        readonly=False,
    )
    trendyol_vat_rate = fields.Integer(string="Trendyol KDV Orani", related="product_variant_id.trendyol_vat_rate", readonly=False)
    trendyol_currency_type = fields.Char(
        string="Trendyol Para Birimi", related="product_variant_id.trendyol_currency_type", readonly=False
    )
    trendyol_use_manual_quantity = fields.Boolean(
        string="Trendyol Icin Manuel Stok",
        related="product_variant_id.trendyol_use_manual_quantity",
        readonly=False,
    )
    trendyol_manual_quantity = fields.Integer(
        string="Trendyol Stok Miktari", related="product_variant_id.trendyol_manual_quantity", readonly=False
    )

    def _get_syncable_variants(self):
        return self.env["product.product"].search(
            [
                ("product_tmpl_id", "in", self.ids),
                ("active", "=", True),
                ("sale_ok", "=", True),
                "|",
                ("default_code", "!=", False),
                ("trendyol_sku", "!=", False),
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
                            "Senkronize edilebilir varyant bulunamadi. SKU/Barkod veya Trendyol Stok Kodu/Barkod alanlarini doldurun ve urunun satisa acik oldugundan emin olun."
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

    trendyol_use_custom_values = fields.Boolean(string="Trendyol Alanlarini Kullan", default=False)
    trendyol_sku = fields.Char(string="Trendyol Stok Kodu")
    trendyol_barcode = fields.Char(string="Trendyol Barkod")
    trendyol_title = fields.Char(string="Trendyol Basligi")
    trendyol_sale_price = fields.Float(string="Trendyol Satis Fiyati", digits="Product Price")
    trendyol_list_price = fields.Float(string="Trendyol Liste Fiyati", digits="Product Price")
    trendyol_vat_rate = fields.Integer(string="Trendyol KDV Orani", default=20)
    trendyol_currency_type = fields.Char(string="Trendyol Para Birimi", default="TRY")
    trendyol_use_manual_quantity = fields.Boolean(string="Trendyol Icin Manuel Stok", default=False)
    trendyol_manual_quantity = fields.Integer(string="Trendyol Stok Miktari")

    def action_sync_to_trendyol(self):
        products = self.filtered(
            lambda p: p.active
            and p.sale_ok
            and (p.default_code or p.trendyol_sku)
            and (p.barcode or p.trendyol_barcode)
        )
        if not products:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Trendyol"),
                        "message": _(
                        "Senkronize edilebilir urun bulunamadi. SKU/Barkod veya Trendyol Stok Kodu/Barkod alanlarini doldurun ve urunun satisa acik oldugundan emin olun."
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

import json

from odoo import fields
from odoo.exceptions import UserError

from .base_service import TrendyolBaseService


class TrendyolProductService(TrendyolBaseService):
    def _products_for_sync(self):
        return self.env["product.product"].search(
            [
                ("sale_ok", "=", True),
                ("active", "=", True),
                "|",
                ("barcode", "!=", False),
                ("product_tmpl_id.trendyol_barcode", "!=", False),
            ]
        )

    def _parse_json(self, raw_value, field_name, product_name):
        if not raw_value:
            return []
        try:
            value = json.loads(raw_value)
        except Exception as exc:
            raise UserError(f"{product_name}: '{field_name}' alani gecerli JSON olmali. ({exc})") from None
        if not isinstance(value, list):
            raise UserError(f"{product_name}: '{field_name}' alani JSON dizi (list) olmali.")
        return value

    def _to_int(self, raw_value, field_name, product_name):
        try:
            return int(raw_value)
        except Exception:
            raise UserError(f"{product_name}: '{field_name}' sayisal olmali.") from None

    def _build_item(self, product):
        template = product.product_tmpl_id
        barcode = template.trendyol_barcode or product.barcode
        reference_code = barcode
        sale_price = product.lst_price or product.list_price or 0.0
        list_price = sale_price
        vat_rate = template.trendyol_vat_rate or (int(product.taxes_id[:1].amount) if product.taxes_id else 20)
        currency = (template.trendyol_currency_type or product.currency_id.name or "TRY").upper()
        quantity = product.qty_available
        title = (product.display_name or "")[:100]
        description = template.trendyol_description or template.description_sale or template.name or title

        missing = []
        if not barcode:
            missing.append("Barkod")
        if not template.trendyol_category_id:
            missing.append("Trendyol Kategori ID")
        if not template.trendyol_brand_id:
            missing.append("Trendyol Marka ID")

        images = self._parse_json(template.trendyol_images_json, "Trendyol Gorseller (JSON)", product.display_name)
        attributes = self._parse_json(template.trendyol_attributes_json, "Trendyol Ozellikler (JSON)", product.display_name)

        if not images:
            missing.append("Trendyol Gorseller (JSON)")
        if not attributes:
            missing.append("Trendyol Ozellikler (JSON)")

        if missing:
            raise UserError(f"{product.display_name}: Eksik alanlar -> {', '.join(missing)}")

        return {
            "barcode": barcode,
            "title": title,
            "productMainId": reference_code,
            "stockCode": reference_code,
            "quantity": max(0, int(quantity)),
            "salePrice": float(sale_price),
            "listPrice": float(list_price),
            "vatRate": int(vat_rate),
            "currencyType": currency,
            "description": description,
            "brandId": self._to_int(template.trendyol_brand_id, "Trendyol Marka ID", product.display_name),
            "categoryId": self._to_int(template.trendyol_category_id, "Trendyol Kategori ID", product.display_name),
            "dimensionalWeight": float(template.trendyol_dimensional_weight or 1.0),
            "images": images,
            "attributes": attributes,
            "modelCode": template.trendyol_model_code or reference_code,
        }

    def sync_products(self, products=None):
        products = products or self._products_for_sync()
        if not products:
            return {"synced": 0, "message": "No products found for sync"}

        supplier_id = self.config["supplier_id"]
        items = [self._build_item(product) for product in products]

        payload = {"items": items}
        response = self._request("POST", f"suppliers/{supplier_id}/v2/products", payload=payload)
        self._create_export_batch("product", payload, response)

        products.mapped("product_tmpl_id").write({"trendyol_last_sync": fields.Datetime.now()})
        return {"synced": len(items), "response": response}

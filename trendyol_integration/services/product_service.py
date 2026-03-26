from odoo import fields

from .base_service import TrendyolBaseService


class TrendyolProductService(TrendyolBaseService):
    def _products_for_sync(self):
        return self.env["product.product"].search([
            ("sale_ok", "=", True),
            ("active", "=", True),
            "|",
            ("default_code", "!=", False),
            ("trendyol_sku", "!=", False),
            "|",
            ("barcode", "!=", False),
            ("trendyol_barcode", "!=", False),
        ])

    def _build_item(self, product):
        sku = product.trendyol_sku or product.default_code
        barcode = product.trendyol_barcode or product.barcode
        title = product.trendyol_title or product.display_name
        sale_price = product.trendyol_sale_price or product.lst_price or product.list_price or 0.0
        list_price = product.trendyol_list_price or sale_price
        vat_rate = product.trendyol_vat_rate or 20
        currency = (product.trendyol_currency_type or "TRY").upper()
        quantity = product.trendyol_manual_quantity if product.trendyol_use_manual_quantity else product.qty_available

        return {
            "barcode": barcode,
            "title": title[:100],
            "productMainId": sku,
            "stockCode": sku,
            "quantity": max(0, int(quantity)),
            "salePrice": float(sale_price),
            "listPrice": float(list_price),
            "vatRate": int(vat_rate),
            "currencyType": currency,
        }

    def sync_products(self, products=None):
        products = products or self._products_for_sync()
        if not products:
            return {"synced": 0, "message": "No products found for sync"}

        supplier_id = self.config["supplier_id"]
        items = [self._build_item(product) for product in products]

        payload = {"items": items}
        response = self._request("POST", f"suppliers/{supplier_id}/v2/products", payload=payload)

        products.mapped("product_tmpl_id").write({"trendyol_last_sync": fields.Datetime.now()})
        return {"synced": len(items), "response": response}

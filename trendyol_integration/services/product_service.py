from odoo import fields

from .base_service import TrendyolBaseService


class TrendyolProductService(TrendyolBaseService):
    def _products_for_sync(self):
        return self.env["product.product"].search([
            ("sale_ok", "=", True),
            ("default_code", "!=", False),
            ("barcode", "!=", False),
            ("active", "=", True),
        ])

    def _build_item(self, product):
        price = product.lst_price or product.list_price or 0.0
        return {
            "barcode": product.barcode,
            "title": product.display_name[:100],
            "productMainId": product.default_code,
            "stockCode": product.default_code,
            "quantity": max(0, int(product.qty_available)),
            "salePrice": float(price),
            "listPrice": float(price),
            "vatRate": 20,
            "currencyType": "TRY",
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

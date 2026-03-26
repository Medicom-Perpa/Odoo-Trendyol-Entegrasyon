from odoo import fields

from .base_service import TrendyolBaseService


class TrendyolProductService(TrendyolBaseService):
    def _products_for_sync(self):
        return self.env["product.product"].search(
            [
                ("sale_ok", "=", True),
                ("active", "=", True),
                "|",
                ("barcode", "!=", False),
                ("trendyol_barcode", "!=", False),
            ]
        )

    def _build_item(self, product):
        barcode = product.trendyol_barcode or product.barcode
        reference_code = barcode
        sale_price = product.lst_price or product.list_price or 0.0
        list_price = sale_price
        vat_rate = int(product.taxes_id[:1].amount) if product.taxes_id else 20
        currency = (product.currency_id.name or "TRY").upper()
        quantity = product.qty_available

        return {
            "barcode": barcode,
            "title": (product.display_name or "")[:100],
            "productMainId": reference_code,
            "stockCode": reference_code,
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

from .base_service import TrendyolBaseService


class TrendyolStockService(TrendyolBaseService):
    def _products_with_barcode(self):
        return self.env["product.product"].search([
            ("active", "=", True),
            "|",
            ("barcode", "!=", False),
            ("trendyol_barcode", "!=", False),
            "|",
            ("default_code", "!=", False),
            ("trendyol_sku", "!=", False),
        ])

    def _build_price_inventory_item(self, product):
        barcode = product.trendyol_barcode or product.barcode
        sale_price = product.trendyol_sale_price or product.lst_price or product.list_price or 0.0
        list_price = product.trendyol_list_price or sale_price
        quantity = product.trendyol_manual_quantity if product.trendyol_use_manual_quantity else product.qty_available
        return {
            "barcode": barcode,
            "quantity": max(0, int(quantity)),
            "salePrice": float(sale_price),
            "listPrice": float(list_price),
        }

    def sync_stocks_to_trendyol(self, products=None):
        products = products or self._products_with_barcode()
        if not products:
            return {"synced": 0, "message": "No products found for stock sync"}

        supplier_id = self.config["supplier_id"]
        payload = {"items": [self._build_price_inventory_item(product) for product in products]}
        response = self._request("POST", f"suppliers/{supplier_id}/products/price-and-inventory", payload=payload)
        return {"synced": len(payload["items"]), "response": response}

    def pull_stocks_from_trendyol(self, page_size=200):
        supplier_id = self.config["supplier_id"]
        page = 0
        updated = 0

        while True:
            response = self._request(
                "GET",
                f"suppliers/{supplier_id}/products",
                params={"page": page, "size": page_size},
            ) or {}

            if isinstance(response, list):
                items = response
            elif isinstance(response, dict):
                items = response.get("content", [])
            else:
                items = []
            if not items:
                break

            for item in items:
                barcode = item.get("barcode")
                quantity = item.get("quantity")
                if barcode is None or quantity is None:
                    continue
                product = self.env["product.product"].search([("trendyol_barcode", "=", barcode)], limit=1)
                if not product:
                    product = self.env["product.product"].search([("barcode", "=", barcode)], limit=1)
                if not product:
                    continue

                company = self.env.company
                location = company.stock_location_id or self.env.ref("stock.stock_location_stock", raise_if_not_found=False)
                if not location:
                    continue

                delta = float(quantity) - product.qty_available
                if abs(delta) < 0.0001:
                    continue

                self.env["stock.quant"]._update_available_quantity(product, location, delta)
                updated += 1

            page += 1
            if len(items) < page_size:
                break

        return {"updated": updated}

from odoo import fields
from odoo.exceptions import UserError

from .base_service import TrendyolBaseService


class TrendyolProductService(TrendyolBaseService):
    def __init__(self, env, api_model):
        super().__init__(env, api_model)
        self._category_cache = {}
        self._brand_cache = {}

    def _products_for_sync(self):
        return self.env["product.product"].search(
            [
                ("sale_ok", "=", True),
                ("active", "=", True),
            ]
        )

    def _get_category_id(self, product):
        category_name = product.categ_id.name if product.categ_id else None
        if not category_name:
            raise UserError(f"{product.display_name}: Urun kategorisi bos olamaz.")
        if category_name in self._category_cache:
            return self._category_cache[category_name]

        data = self.api_model.api_get_categories()
        categories = data.get("categories", []) if isinstance(data, dict) else []
        for category in categories:
            if (category.get("name") or "").strip().lower() == category_name.strip().lower():
                category_id = int(category.get("id"))
                self._category_cache[category_name] = category_id
                return category_id

        raise UserError(f"{product.display_name}: Trendyol kategorisi bulunamadi ({category_name}).")

    def _get_brand_id(self, product):
        brand_name = product.company_id.name
        if not brand_name:
            raise UserError(f"{product.display_name}: Marka eslesmesi icin sirket adi bos olamaz.")
        if brand_name in self._brand_cache:
            return self._brand_cache[brand_name]

        data = self.api_model.api_search_brand(brand_name)
        brands = data.get("brands", []) if isinstance(data, dict) else []
        if not brands:
            raise UserError(f"{product.display_name}: Trendyol marka bulunamadi ({brand_name}).")
        brand_id = int(brands[0].get("id"))
        self._brand_cache[brand_name] = brand_id
        return brand_id

    def _get_images(self, product):
        base_url = self.env["ir.config_parameter"].sudo().get_param("web.base.url")
        if not base_url:
            raise UserError("web.base.url ayari bos. Gorsel olusturulamadi.")
        image_url = f"{base_url}/web/image/product.template/{product.product_tmpl_id.id}/image_1920"
        return [{"url": image_url}]

    def _get_attributes(self, product, category_id):
        category_attrs = self.api_model.api_get_category_attributes(category_id)
        allowed = {}
        for item in category_attrs.get("categoryAttributes", []) if isinstance(category_attrs, dict) else []:
            attr = item.get("attribute") or {}
            attr_name = (attr.get("name") or "").strip().lower()
            if not attr_name:
                continue
            values = {
                (val.get("name") or "").strip().lower(): val.get("id")
                for val in item.get("attributeValues", [])
                if val.get("id")
            }
            allowed[attr_name] = {"id": attr.get("id"), "values": values}

        attrs = []
        for ptav in product.product_template_attribute_value_ids:
            attr_name = (ptav.attribute_id.name or "").strip().lower()
            value_name = (ptav.name or "").strip().lower()
            meta = allowed.get(attr_name)
            if not meta:
                continue
            value_id = meta["values"].get(value_name)
            if not value_id:
                continue
            attrs.append({"attributeId": int(meta["id"]), "attributeValueId": int(value_id)})
        return attrs

    def _build_item(self, product):
        if not product.barcode:
            product.barcode = self.env["ir.sequence"].next_by_code("trendyol.integration.barcode")

        barcode = product.barcode
        reference_code = barcode
        sale_price = product.lst_price or product.list_price or 0.0
        list_price = sale_price
        vat_rate = int(product.taxes_id[:1].amount) if product.taxes_id else 20
        currency = (product.currency_id.name or "TRY").upper()
        quantity = product.qty_available

        category_id = self._get_category_id(product)
        brand_id = self._get_brand_id(product)
        images = self._get_images(product)
        attributes = self._get_attributes(product, category_id)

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
            "description": product.product_tmpl_id.description_sale or product.display_name,
            "brandId": brand_id,
            "categoryId": category_id,
            "dimensionalWeight": 1.0,
            "images": images,
            "attributes": attributes,
            "modelCode": reference_code,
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

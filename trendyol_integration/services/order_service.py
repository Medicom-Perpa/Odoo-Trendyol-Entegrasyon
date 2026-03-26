from datetime import timedelta

from odoo import fields

from .base_service import TrendyolBaseService


class TrendyolOrderService(TrendyolBaseService):
    def _extract_orders(self, response):
        if isinstance(response, list):
            return response
        return response.get("content") or response.get("orders") or []

    def _partner_vals(self, order):
        shipment = order.get("shipmentAddress") or order.get("invoiceAddress") or {}
        full_name = " ".join(filter(None, [shipment.get("firstName"), shipment.get("lastName")])) or "Trendyol Customer"
        return {
            "name": full_name,
            "email": order.get("customerEmail") or shipment.get("email"),
            "phone": shipment.get("phone"),
            "street": shipment.get("address1") or shipment.get("fullAddress"),
            "city": shipment.get("city"),
            "zip": shipment.get("postalCode"),
            "country_id": self.env.ref("base.tr").id if self.env.ref("base.tr", raise_if_not_found=False) else False,
        }

    def _find_or_create_partner(self, order):
        email = order.get("customerEmail")
        partner = self.env["res.partner"]
        if email:
            partner = partner.search([( "email", "=", email)], limit=1)
        if partner:
            return partner
        return self.env["res.partner"].create(self._partner_vals(order))

    def _find_product(self, line):
        barcode = line.get("barcode")
        stock_code = line.get("merchantSku") or line.get("stockCode")
        product_model = self.env["product.product"]
        if barcode:
            product = product_model.search([( "barcode", "=", barcode)], limit=1)
            if product:
                return product
        if stock_code:
            return product_model.search([( "default_code", "=", stock_code)], limit=1)
        return product_model.browse()

    def _status_from_order(self, order):
        return order.get("status") or "Created"

    def pull_orders(self):
        supplier_id = self.config["supplier_id"]
        lookback = int(self.env["ir.config_parameter"].sudo().get_param("trendyol_integration.order_lookback_hours", "24"))
        date_from = (fields.Datetime.now() - timedelta(hours=lookback)).strftime("%Y-%m-%dT%H:%M:%S")

        response = self._request(
            "GET",
            f"sellers/{supplier_id}/orders",
            params={"startDate": date_from, "page": 0, "size": 200},
            use_order_base=True,
        )
        orders = self._extract_orders(response)

        created = 0
        skipped = 0
        for order in orders:
            order_id = str(order.get("id") or order.get("orderNumber") or "")
            if not order_id:
                skipped += 1
                continue

            origin = f"Trendyol-{order_id}"
            existing = self.env["sale.order"].search([( "origin", "=", origin)], limit=1)
            if existing:
                skipped += 1
                continue

            partner = self._find_or_create_partner(order)
            order_line_vals = []
            for line in order.get("lines", []) or order.get("items", []):
                product = self._find_product(line)
                if not product:
                    continue
                qty = line.get("quantity") or 1
                price = line.get("price") or line.get("amount") or product.lst_price
                order_line_vals.append(
                    (
                        0,
                        0,
                        {
                            "product_id": product.id,
                            "name": line.get("productName") or product.display_name,
                            "product_uom_qty": qty,
                            "price_unit": price,
                        },
                    )
                )

            if not order_line_vals:
                skipped += 1
                continue

            self.env["sale.order"].create(
                {
                    "partner_id": partner.id,
                    "origin": origin,
                    "trendyol_order_id": order_id,
                    "trendyol_status": self._status_from_order(order),
                    "order_line": order_line_vals,
                }
            )
            created += 1

        return {"created": created, "skipped": skipped, "total": len(orders)}

    def _compute_trendyol_status(self, sale_order):
        if sale_order.state in ("draft", "sent"):
            return "Created"
        if sale_order.state == "sale":
            if sale_order.picking_ids.filtered(lambda p: p.state == "done"):
                if sale_order.invoice_ids.filtered(lambda m: m.state == "posted"):
                    return "Delivered"
                return "Shipped"
            return "Picking"
        if sale_order.state == "cancel":
            return "Cancelled"
        return "Created"

    def push_order_statuses(self):
        supplier_id = self.config["supplier_id"]
        orders = self.env["sale.order"].search([( "trendyol_order_id", "!=", False)])

        synced = 0
        for order in orders:
            status = self._compute_trendyol_status(order)
            if order.trendyol_status == status:
                continue

            payload = {"status": status}
            self._request(
                "PUT",
                f"suppliers/{supplier_id}/orders/{order.trendyol_order_id}/status",
                payload=payload,
            )
            order.trendyol_status = status
            synced += 1

        return {"synced": synced, "total": len(orders)}

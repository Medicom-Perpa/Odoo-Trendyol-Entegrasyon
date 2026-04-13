import json

from odoo import api, fields, models


class TrendyolExportBatch(models.Model):
    _name = "trendyol.export.batch"
    _description = "Trendyol Export Batch"
    _order = "create_date desc"

    name = fields.Char(string="Batch ID", required=True, index=True)
    state = fields.Selection(
        selection=[("draft", "Draft"), ("sent", "Sent"), ("done", "Done"), ("error", "Error")],
        default="draft",
        required=True,
        index=True,
    )
    batch_type = fields.Selection(
        selection=[("product", "Product"), ("stock", "Stock"), ("price", "Price")],
        required=True,
        index=True,
    )
    request_payload = fields.Text()
    response_payload = fields.Text()
    result_payload = fields.Text(string="Result")
    error_message = fields.Text()

    _sql_constraints = [
        ("trendyol_export_batch_name_uniq", "unique(name)", "Batch ID must be unique."),
    ]

    def _extract_barcodes(self):
        self.ensure_one()
        if not self.request_payload:
            return []
        try:
            payload = json.loads(self.request_payload)
        except Exception:
            return []
        items = payload.get("items", []) if isinstance(payload, dict) else []
        barcodes = [str(item.get("barcode")) for item in items if item.get("barcode")]
        return list(dict.fromkeys(barcodes))

    def _mark_related_products_synced(self):
        now = fields.Datetime.now()
        for batch in self:
            barcodes = batch._extract_barcodes()
            if not barcodes:
                continue
            products = self.env["product.product"].search([
                "|",
                ("barcode", "in", barcodes),
                ("product_tmpl_id.trendyol_barcode", "in", barcodes),
            ])
            if products:
                products.mapped("product_tmpl_id").write({"trendyol_last_sync": now})

    def action_check_status(self):
        for batch in self:
            response = self.env["trendyol.api"].api_check_batch_status(batch.name)
            if not isinstance(response, dict):
                batch.state = "error"
                batch.error_message = "Unexpected batch response format"
                continue

            batch.result_payload = json.dumps(response, ensure_ascii=True)
            status = response.get("status")

            if status == "COMPLETED":
                items = response.get("items", [])
                failed = [item for item in items if item.get("status") == "FAILED"]
                if failed:
                    batch.state = "error"
                    batch.error_message = json.dumps(failed, ensure_ascii=True)
                else:
                    batch.state = "done"
                    batch.error_message = False
            elif status in ("IN_PROGRESS", "PENDING"):
                batch.state = "sent"
            elif status == "FAILED":
                batch.state = "error"
                batch.error_message = json.dumps(response, ensure_ascii=True)
            else:
                batch.state = "sent"

        self.filtered(lambda b: b.state == "done")._mark_related_products_synced()
        return True

    @api.model
    def check_pending_batches(self):
        batches = self.search([("state", "=", "sent")], limit=200)
        if batches:
            batches.action_check_status()
        return True

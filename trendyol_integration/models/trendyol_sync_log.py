from odoo import fields, models


class TrendyolSyncLog(models.Model):
    _name = "trendyol.sync.log"
    _description = "Trendyol Sync Log"
    _order = "create_date desc"

    name = fields.Char(required=True)
    operation = fields.Char(required=True, default="api")
    level = fields.Char(required=True, default="info")
    message = fields.Text(required=True)
    payload = fields.Text()
    response = fields.Text()

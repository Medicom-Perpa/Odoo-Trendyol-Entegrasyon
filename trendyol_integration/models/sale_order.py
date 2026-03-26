from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    trendyol_order_id = fields.Char(string="Trendyol Order ID", copy=False, index=True)
    trendyol_status = fields.Char(string="Trendyol Status", copy=False)

    def action_trendyol_push_status(self):
        return self.env["trendyol.api"].action_push_order_statuses()

{
    "name": "Trendyol Integration",
    "version": "18.0.1.0.0",
    "summary": "Full Trendyol marketplace integration for Odoo 18",
    "author": "Custom",
    "license": "LGPL-3",
    "depends": ["base", "base_setup", "product", "sale_management", "stock", "account"],
    "data": [
        "security/ir.model.access.csv",
        "views/res_config_settings_views.xml",
        "views/product_views.xml",
        "views/trendyol_sync_log_views.xml",
        "views/trendyol_export_batch_views.xml",
        "data/barcode_sequence.xml",
        "data/cron_jobs.xml",
    ],
    "application": False,
    "installable": True,
}

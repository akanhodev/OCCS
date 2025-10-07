
from odoo import SUPERUSER_ID
from odoo.api import Environment

def _safe_get_ref(env, xmlid):
    try:
        return env.ref(xmlid)
    except Exception:
        return None

def _assign_paperformat(env):
    paper = _safe_get_ref(env, "invoice_noheader_footer_odoo18.paperformat_noheader_invoice")
    if not paper:
        return
    for rid in ["account.report_invoice_document", "account.report_invoice_with_payments", "account.action_report_invoice"]:
        rep = _safe_get_ref(env, rid)
        if rep and rep._name == "ir.actions.report":
            rep.sudo().write({"paperformat_id": paper.id})

def post_init_hook(arg1, registry=None):
    # Odoo 18+: post_init_hook(env) ; Legacy: post_init_hook(cr, registry)
    if registry is None:
        env = arg1 if isinstance(arg1, Environment) else Environment(arg1.cr, SUPERUSER_ID, {})
    else:
        env = Environment(arg1, SUPERUSER_ID, {})
    _assign_paperformat(env)

from odoo import http
from odoo.http import request
from odoo.addons.web.controllers.main import ReportController
from PyPDF2 import PdfMerger
import io
import os

class ReportSaleWithConditions(ReportController):

    @http.route(['/report/pdf/sale.report_saleorder/<int:doc_id>'], type='http', auth='user')
    def report_sale_order_with_conditions(self, doc_id, **kw):
        response = super().report_download(f'/report/pdf/sale.report_saleorder/{doc_id}', **kw)
        sale_order = request.env['sale.order'].sudo().browse(doc_id)

        if not sale_order.exists():
            return response

        original_pdf = io.BytesIO(response.data)

        addon_path = request.env['ir.module.module']._get_module_path('sale_order_conditions_pdf')
        conditions_path = os.path.join(addon_path, 'static', 'src', 'pdf', 'conditions_achats.pdf')
        with open(conditions_path, 'rb') as f:
            conditions_pdf = io.BytesIO(f.read())

        merger = PdfMerger()
        merger.append(original_pdf)
        merger.append(conditions_pdf)

        final_pdf = io.BytesIO()
        merger.write(final_pdf)
        merger.close()
        final_pdf.seek(0)

        response.data = final_pdf.read()
        response.headers['Content-Length'] = str(len(response.data))
        return response

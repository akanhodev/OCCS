import json
import logging
from datetime import datetime, timedelta
from odoo import http, fields
from odoo.http import request
from odoo.exceptions import ValidationError, AccessError
import werkzeug.exceptions

_logger = logging.getLogger(__name__)

class APIHelper:
    """Classe utilitaire pour les opérations communes de l'API"""
    
    @staticmethod
    def validate_session(session_id):
        """Valide le session_id et retourne l'utilisateur"""
        if not session_id:
            raise werkzeug.exceptions.Unauthorized("Session ID manquant")
        
        session = request.env['ir.http'].session_store.get(session_id)
        if not session or not session.get('uid'):
            raise werkzeug.exceptions.Unauthorized("Session invalide")
        
        # Vérifier l'expiration
        if session.get('expiration') and datetime.now() > datetime.fromisoformat(session.get('expiration')):
            raise werkzeug.exceptions.Unauthorized("Session expirée")
        
        return session.get('uid')
    
    @staticmethod
    def json_response(data, status=200):
        """Retourne une réponse JSON standardisée"""
        return werkzeug.wrappers.Response(
            json.dumps(data, ensure_ascii=False, default=str),
            status=status,
            mimetype='application/json'
        )
    
    @staticmethod
    def error_response(message, status=400):
        """Retourne une réponse d'erreur JSON"""
        return APIHelper.json_response({"error": message}, status)
    
class AuthController(http.Controller):
    """Contrôleur pour l'authentification"""
    
    @http.route('/auth/login', type='http', auth='none', methods=['POST'], csrf=False)
    def login(self):
        try:
            data = json.loads(request.httprequest.data)
            login = data.get('login')
            password = data.get('password')
            database = data.get('database', request.db)
            
            if not login or not password:
                return APIHelper.error_response("Login et mot de passe requis", 400)
            
            # Authentification
            uid = request.session.authenticate(database, login, password)
            if not uid:
                return APIHelper.error_response("Identifiants invalides", 401)
            
            # Créer une session avec expiration
            session_id = request.session.sid
            expiration = datetime.now() + timedelta(hours=24)
            
            # Stocker les informations dans la session
            request.session['expiration'] = expiration.isoformat()
            
            return APIHelper.json_response({
                'session_id': session_id,
                'uid': uid,
                'expiration': expiration.isoformat()
            })
            
        except Exception as e:
            _logger.error(f"Erreur lors de la connexion: {e}")
            return APIHelper.error_response("Erreur serveur", 500)
    
    @http.route('/auth/refresh', type='http', auth='none', methods=['POST'], csrf=False)
    def refresh(self):
        try:
            data = json.loads(request.httprequest.data)
            session_id = data.get('session_id')
            
            # Valider la session existante
            APIHelper.validate_session(session_id)
            
            # Prolonger l'expiration
            expiration = datetime.now() + timedelta(hours=24)
            request.session['expiration'] = expiration.isoformat()
            
            return APIHelper.json_response({
                'session_id': session_id,
                'expiration': expiration.isoformat()
            })
            
        except werkzeug.exceptions.Unauthorized:
            return APIHelper.error_response("Session invalide", 401)
        except Exception as e:
            _logger.error(f"Erreur lors du renouvellement: {e}")
            return APIHelper.error_response("Erreur serveur", 500)
    
    @http.route('/auth/logout', type='http', auth='none', methods=['POST'], csrf=False)
    def logout(self):
        try:
            data = json.loads(request.httprequest.data)
            session_id = data.get('session_id')
            
            # Invalider la session
            if session_id:
                request.session.logout()
            
            return APIHelper.json_response({"message": "Session fermée"})
            
        except Exception as e:
            _logger.error(f"Erreur lors de la déconnexion: {e}")
            return APIHelper.error_response("Erreur serveur", 500)
class ClientController(http.Controller):
    """Contrôleur pour la gestion des clients B2B"""
    
    @http.route('/clients', type='http', auth='none', methods=['GET'], csrf=False)
    def get_clients(self):
        try:
            session_id = request.httprequest.headers.get('session_id')
            APIHelper.validate_session(session_id)
            
            clients = request.env['res.partner'].search([
                ('is_company', '=', True),
                ('customer_rank', '>', 0)
            ])
            
            client_data = []
            for client in clients:
                client_data.append({
                    'id': client.id,
                    'name': client.name,
                    'email': client.email,
                    'phone': client.phone,
                    'num_rccm': client.num_rccm,
                    'vat': client.vat,
                    'street': client.street,
                    'city': client.city,
                    'country': client.country_id.name if client.country_id else None
                })
            
            return APIHelper.json_response(client_data)
            
        except werkzeug.exceptions.Unauthorized as e:
            return APIHelper.error_response(str(e), 401)
        except Exception as e:
            _logger.error(f"Erreur lors de la récupération des clients: {e}")
            return APIHelper.error_response("Erreur serveur", 500)
    
    @http.route('/clients', type='http', auth='none', methods=['POST'], csrf=False)
    def create_client(self):
        try:
            session_id = request.httprequest.headers.get('session_id')
            APIHelper.validate_session(session_id)
            
            data = json.loads(request.httprequest.data)
            company_data = data.get('company', {})
            representative_data = data.get('representative', {})
            
            # Vérifier si le client existe déjà
            existing_client = request.env['res.partner'].search([
                ('num_rccm', '=', company_data.get('num_rccm'))
            ])
            if existing_client:
                return APIHelper.error_response("Client avec ce RCCM existe déjà", 409)
            
            # Créer l'entreprise
            company_vals = {
                'name': company_data.get('name'),
                'email': company_data.get('email'),
                'phone': company_data.get('phone'),
                'mobile': company_data.get('mobile'),
                'website': company_data.get('website'),
                'num_rccm': company_data.get('num_rccm'),
                'vat': company_data.get('vat'),
                'street': company_data.get('street'),
                'city': company_data.get('city'),
                'is_company': True,
                'customer_rank': 1,
                'legal_stauts_id': company_data.get('legal_stauts_id'),
                'segmentation_id': company_data.get('segmentation_id'),
                'regime_imposition_id': company_data.get('regime_imposition_id'),
            }
            
            if company_data.get('country'):
                country = request.env['res.country'].search([('name', '=', company_data.get('country'))])
                if country:
                    company_vals['country_id'] = country.id
            
            company = request.env['res.partner'].create(company_vals)
            
            # Créer le représentant
            if representative_data:
                representative_vals = {
                    'name': representative_data.get('name'),
                    'email': representative_data.get('email'),
                    'phone': representative_data.get('phone'),
                    'mobile': representative_data.get('mobile'),
                    'function': representative_data.get('function'),
                    'title': representative_data.get('title'),
                    'id_number': representative_data.get('id_number'),
                    'parent_id': company.id,
                    'is_company': False,
                }
                request.env['res.partner'].create(representative_vals)
            
            return APIHelper.json_response({
                'id': company.id,
                'message': 'Client créé avec succès'
            }, 201)
            
        except werkzeug.exceptions.Unauthorized as e:
            return APIHelper.error_response(str(e), 401)
        except Exception as e:
            _logger.error(f"Erreur lors de la création du client: {e}")
            return APIHelper.error_response("Erreur lors de la création", 400)
    
    @http.route('/clients/<string:num_rccm>', type='http', auth='none', methods=['GET'], csrf=False)
    def get_client(self, num_rccm):
        try:
            session_id = request.httprequest.headers.get('session_id')
            APIHelper.validate_session(session_id)
            
            client = request.env['res.partner'].search([
                ('num_rccm', '=', num_rccm),
                ('is_company', '=', True)
            ])
            
            if not client:
                return APIHelper.error_response("Client non trouvé", 404)
            
            # Récupérer les représentants
            representatives = request.env['res.partner'].search([
                ('parent_id', '=', client.id),
                ('is_company', '=', False)
            ])
            
            client_data = {
                'id': client.id,
                'name': client.name,
                'email': client.email,
                'phone': client.phone,
                'mobile': client.mobile,
                'website': client.website,
                'num_rccm': client.num_rccm,
                'vat': client.vat,
                'street': client.street,
                'city': client.city,
                'country': client.country_id.name if client.country_id else None,
                'representatives': [{
                    'id': rep.id,
                    'name': rep.name,
                    'email': rep.email,
                    'phone': rep.phone,
                    'mobile': rep.mobile,
                    'function': rep.function,
                    'title': rep.title,
                    'id_number': rep.id_number,
                } for rep in representatives]
            }
            
            return APIHelper.json_response(client_data)
            
        except werkzeug.exceptions.Unauthorized as e:
            return APIHelper.error_response(str(e), 401)
        except Exception as e:
            _logger.error(f"Erreur lors de la récupération du client: {e}")
            return APIHelper.error_response("Erreur serveur", 500)
    
    @http.route('/clients/<string:num_rccm>', type='http', auth='none', methods=['PUT'], csrf=False)
    def update_client(self, num_rccm):
        try:
            session_id = request.httprequest.headers.get('session_id')
            APIHelper.validate_session(session_id)
            
            data = json.loads(request.httprequest.data)
            
            client = request.env['res.partner'].search([
                ('num_rccm', '=', num_rccm),
                ('is_company', '=', True)
            ])
            
            if not client:
                return APIHelper.error_response("Client non trouvé", 404)
            
            # Mettre à jour les champs autorisés
            update_vals = {}
            allowed_fields = ['email', 'phone', 'website', 'mobile', 'vat', 
                            'legal_stauts_id', 'segmentation_id', 'regime_imposition_id']
            
            for field in allowed_fields:
                if field in data:
                    update_vals[field] = data[field]
            
            if update_vals:
                client.write(update_vals)
            
            return APIHelper.json_response({'message': 'Client mis à jour avec succès'})
            
        except werkzeug.exceptions.Unauthorized as e:
            return APIHelper.error_response(str(e), 401)
        except Exception as e:
            _logger.error(f"Erreur lors de la mise à jour du client: {e}")
            return APIHelper.error_response("Erreur lors de la mise à jour", 400)
    
    @http.route('/clients/<string:num_rccm>', type='http', auth='none', methods=['DELETE'], csrf=False)
    def delete_client(self, num_rccm):
        try:
            session_id = request.httprequest.headers.get('session_id')
            APIHelper.validate_session(session_id)
            
            client = request.env['res.partner'].search([
                ('num_rccm', '=', num_rccm),
                ('is_company', '=', True)
            ])
            
            if not client:
                return APIHelper.error_response("Client non trouvé", 404)
            
            # Supprimer les représentants associés
            representatives = request.env['res.partner'].search([
                ('parent_id', '=', client.id)
            ])
            representatives.unlink()
            
            # Supprimer le client
            client.unlink()
            
            return APIHelper.json_response({}, 204)
            
        except werkzeug.exceptions.Unauthorized as e:
            return APIHelper.error_response(str(e), 401)
        except Exception as e:
            _logger.error(f"Erreur lors de la suppression du client: {e}")
            return APIHelper.error_response("Erreur lors de la suppression", 400)


class AbonnementController(http.Controller):
    """Contrôleur pour la gestion des abonnements"""
    
    @http.route('/abonnements', type='http', auth='none', methods=['POST'], csrf=False)
    def create_abonnement(self):
        try:
            session_id = request.httprequest.headers.get('session_id')
            APIHelper.validate_session(session_id)
            
            data = json.loads(request.httprequest.data)
            
            # Rechercher le client
            client = request.env['res.partner'].search([
                ('num_rccm', '=', data.get('num_rccm'))
            ])
            if not client:
                return APIHelper.error_response("Client non trouvé", 404)
            
            # Créer l'abonnement
            subscription_vals = {
                'partner_id': client.id,
                'date_start': data.get('start_date'),
                'recurring_next_date': data.get('start_date'),
                'recurring_rule_type': 'monthly',  # ou selon data.get('recurring_rule_type')
                'recurring_interval': data.get('recurring_interval', 1),
                'plan_id': data.get('plan_id'),
                'next_invoice_date': data.get('next_invoice_date'),
                'domaine_id': data.get('domaine_id'),
                'type_prestation': data.get('type_prestation'),
                'origin': data.get('origin'),
            }
            
            subscription = request.env['sale.subscription'].create(subscription_vals)
            
            # Créer les lignes d'abonnement
            for line_data in data.get('lines', []):
                product = request.env['product.product'].search([
                    ('default_code', '=', line_data.get('ref_product'))
                ])
                if product:
                    line_vals = {
                        'subscription_id': subscription.id,
                        'product_id': product.id,
                        'quantity': line_data.get('product_uom_quantity'),
                        'price_unit': line_data.get('price_unit'),
                    }
                    request.env['sale.subscription.line'].create(line_vals)
            
            return APIHelper.json_response({
                'id': subscription.id,
                'ref_number': subscription.code,
                'message': 'Abonnement créé avec succès'
            }, 201)
            
        except werkzeug.exceptions.Unauthorized as e:
            return APIHelper.error_response(str(e), 401)
        except Exception as e:
            _logger.error(f"Erreur lors de la création de l'abonnement: {e}")
            return APIHelper.error_response("Erreur lors de la création", 400)
    
    @http.route('/abonnements/<string:ref_number>', type='http', auth='none', methods=['GET'], csrf=False)
    def get_abonnement(self, ref_number):
        try:
            session_id = request.httprequest.headers.get('session_id')
            APIHelper.validate_session(session_id)
            
            subscription = request.env['sale.subscription'].search([
                ('code', '=', ref_number)
            ])
            
            if not subscription:
                return APIHelper.error_response("Abonnement non trouvé", 404)
            
            # Récupérer les lignes
            lines = []
            for line in subscription.recurring_invoice_line_ids:
                lines.append({
                    'id': line.id,
                    'product_name': line.product_id.name,
                    'ref_product': line.product_id.default_code,
                    'quantity': line.quantity,
                    'price_unit': line.price_unit,
                    'price_subtotal': line.price_subtotal,
                })
            
            subscription_data = {
                'id': subscription.id,
                'ref_number': subscription.code,
                'partner_name': subscription.partner_id.name,
                'num_rccm': subscription.partner_id.num_rccm,
                'state': subscription.stage_id.name,
                'date_start': subscription.date_start,
                'recurring_next_date': subscription.recurring_next_date,
                'recurring_rule_type': subscription.recurring_rule_type,
                'recurring_interval': subscription.recurring_interval,
                'lines': lines
            }
            
            return APIHelper.json_response(subscription_data)
            
        except werkzeug.exceptions.Unauthorized as e:
            return APIHelper.error_response(str(e), 401)
        except Exception as e:
            _logger.error(f"Erreur lors de la récupération de l'abonnement: {e}")
            return APIHelper.error_response("Erreur serveur", 500)
    
    @http.route('/abonnements/<string:ref_number>', type='http', auth='none', methods=['PUT'], csrf=False)
    def update_abonnement(self, ref_number):
        try:
            session_id = request.httprequest.headers.get('session_id')
            APIHelper.validate_session(session_id)
            
            data = json.loads(request.httprequest.data)
            
            subscription = request.env['sale.subscription'].search([
                ('code', '=', ref_number)
            ])
            
            if not subscription:
                return APIHelper.error_response("Abonnement non trouvé", 404)
            
            # Mettre à jour les champs autorisés
            update_vals = {}
            if 'plan_id' in data:
                update_vals['plan_id'] = data['plan_id']
            if 'next_invoice_date' in data:
                update_vals['next_invoice_date'] = data['next_invoice_date']
            
            if update_vals:
                subscription.write(update_vals)
            
            # Mettre à jour les lignes si nécessaire
            if 'lines' in data:
                # Supprimer les anciennes lignes
                subscription.recurring_invoice_line_ids.unlink()
                
                # Créer les nouvelles lignes
                for line_data in data['lines']:
                    product = request.env['product.product'].search([
                        ('default_code', '=', line_data.get('ref_product'))
                    ])
                    if product:
                        line_vals = {
                            'subscription_id': subscription.id,
                            'product_id': product.id,
                            'quantity': line_data.get('product_uom_quantity'),
                            'price_unit': line_data.get('price_unit'),
                        }
                        request.env['sale.subscription.line'].create(line_vals)
            
            return APIHelper.json_response({'message': 'Abonnement mis à jour avec succès'})
            
        except werkzeug.exceptions.Unauthorized as e:
            return APIHelper.error_response(str(e), 401)
        except Exception as e:
            _logger.error(f"Erreur lors de la mise à jour de l'abonnement: {e}")
            return APIHelper.error_response("Erreur lors de la mise à jour", 400)
    
    @http.route('/abonnements/<int:subscription_id>', type='http', auth='none', methods=['DELETE'], csrf=False)
    def delete_abonnement(self, subscription_id):
        try:
            session_id = request.httprequest.headers.get('session_id')
            APIHelper.validate_session(session_id)
            
            subscription = request.env['sale.subscription'].browse(subscription_id)
            
            if not subscription.exists():
                return APIHelper.error_response("Abonnement non trouvé", 404)
            
            subscription.unlink()
            
            return APIHelper.json_response({}, 204)
            
        except werkzeug.exceptions.Unauthorized as e:
            return APIHelper.error_response(str(e), 401)
        except Exception as e:
            _logger.error(f"Erreur lors de la suppression de l'abonnement: {e}")
            return APIHelper.error_response("Erreur lors de la suppression", 400)


class FactureController(http.Controller):
    """Contrôleur pour la gestion des factures"""
    
    @http.route('/factures', type='http', auth='none', methods=['GET'], csrf=False)
    def get_factures(self):
        try:
            session_id = request.httprequest.headers.get('session_id')
            APIHelper.validate_session(session_id)
            
            invoices = request.env['account.move'].search([
                ('move_type', '=', 'out_invoice')
            ])
            
            invoice_data = []
            for invoice in invoices:
                invoice_data.append({
                    'id': invoice.id,
                    'name': invoice.name,
                    'partner_name': invoice.partner_id.name,
                    'invoice_date': invoice.invoice_date,
                    'amount_total': invoice.amount_total,
                    'state': invoice.state,
                    'origin': invoice.invoice_origin,
                })
            
            return APIHelper.json_response(invoice_data)
            
        except werkzeug.exceptions.Unauthorized as e:
            return APIHelper.error_response(str(e), 401)
        except Exception as e:
            _logger.error(f"Erreur lors de la récupération des factures: {e}")
            return APIHelper.error_response("Erreur serveur", 500)
    
    @http.route('/factures', type='http', auth='none', methods=['POST'], csrf=False)
    def create_facture(self):
        try:
            session_id = request.httprequest.headers.get('session_id')
            APIHelper.validate_session(session_id)
            
            data = json.loads(request.httprequest.data)
            
            # Rechercher le client
            client = request.env['res.partner'].search([
                ('num_rccm', '=', data.get('num_rccm'))
            ])
            if not client:
                return APIHelper.error_response("Client non trouvé", 404)
            
            # Créer la facture
            invoice_vals = {
                'move_type': 'out_invoice',
                'partner_id': client.id,
                'invoice_date': data.get('invoice_date'),
                'journal_id': data.get('journal_id'),
                'domaine_id': data.get('domaine_id'),
                'invoice_origin': data.get('origin'),
                'invoice_line_ids': []
            }
            
            # Créer les lignes de facture
            for line_data in data.get('invoice_lines', []):
                product = request.env['product.product'].search([
                    ('default_code', '=', line_data.get('ref_product'))
                ])
                if product:
                    line_vals = (0, 0, {
                        'product_id': product.id,
                        'name': line_data.get('description', product.name),
                        'quantity': line_data.get('product_uom_quantity'),
                        'price_unit': line_data.get('price_unit'),
                        'account_id': product.categ_id.property_account_income_categ_id.id,
                    })
                    invoice_vals['invoice_line_ids'].append(line_vals)
            
            invoice = request.env['account.move'].create(invoice_vals)
            
            return APIHelper.json_response({
                'id': invoice.id,
                'name': invoice.name,
                'message': 'Facture créée avec succès'
            }, 201)
            
        except werkzeug.exceptions.Unauthorized as e:
            return APIHelper.error_response(str(e), 401)
        except Exception as e:
            _logger.error(f"Erreur lors de la création de la facture: {e}")
            return APIHelper.error_response("Erreur lors de la création", 400)
    
    @http.route('/factures/<string:reference>', type='http', auth='none', methods=['GET'], csrf=False)
    def get_facture(self, reference):
        try:
            session_id = request.httprequest.headers.get('session_id')
            APIHelper.validate_session(session_id)
            
            invoice = request.env['account.move'].search([
                ('name', '=', reference),
                ('move_type', '=', 'out_invoice')
            ])
            
            if not invoice:
                return APIHelper.error_response("Facture non trouvée", 404)
            
            # Récupérer les lignes
            lines = []
            for line in invoice.invoice_line_ids:
                lines.append({
                    'id': line.id,
                    'product_name': line.product_id.name,
                    'ref_product': line.product_id.default_code,
                    'description': line.name,
                    'quantity': line.quantity,
                    'price_unit': line.price_unit,
                    'price_subtotal': line.price_subtotal,
                })
            
            invoice_data = {
                'id': invoice.id,
                'name': invoice.name,
                'partner_name': invoice.partner_id.name,
                'num_rccm': invoice.partner_id.num_rccm,
                'invoice_date': invoice.invoice_date,
                'amount_untaxed': invoice.amount_untaxed,
                'amount_tax': invoice.amount_tax,
                'amount_total': invoice.amount_total,
                'state': invoice.state,
                'origin': invoice.invoice_origin,
                'lines': lines
            }
            
            return APIHelper.json_response(invoice_data)
            
        except werkzeug.exceptions.Unauthorized as e:
            return APIHelper.error_response(str(e), 401)
        except Exception as e:
            _logger.error(f"Erreur lors de la récupération de la facture: {e}")
            return APIHelper.error_response("Erreur serveur", 500)


class PaiementController(http.Controller):
    """Contrôleur pour la gestion des paiements"""
    
    @http.route('/paiements', type='http', auth='none', methods=['GET'], csrf=False)
    def get_paiements(self):
        try:
            session_id = request.httprequest.headers.get('session_id')
            APIHelper.validate_session(session_id)
            
            origin = request.httprequest.args.get('origin')
            
            domain = [('partner_type', '=', 'customer')]
            if origin:
                domain.append(('origin', '=', origin))
            
            payments = request.env['account.payment'].search(domain)
            
            payment_data = []
            for payment in payments:
                payment_data.append({
                    'id': payment.id,
                    'name': payment.name,
                    'partner_name': payment.partner_id.name,
                    'amount': payment.amount,
                    'date': payment.date,
                    'state': payment.state,
                    'ref': payment.ref,
                    'origin': payment.origin,
                })
            
            return APIHelper.json_response(payment_data)
            
        except werkzeug.exceptions.Unauthorized as e:
            return APIHelper.error_response(str(e), 401)
        except Exception as e:
            _logger.error(f"Erreur lors de la récupération des paiements: {e}")
            return APIHelper.error_response("Erreur serveur", 500)
    
    @http.route('/paiements', type='http', auth='none', methods=['POST'], csrf=False)
    def create_paiement(self):
        try:
            session_id = request.httprequest.headers.get('session_id')
            APIHelper.validate_session(session_id)
            
            data = json.loads(request.httprequest.data)
            
            # Rechercher le client
            client = request.env['res.partner'].search([
                ('num_rccm', '=', data.get('num_rccm'))
            ])
            if not client:
                return APIHelper.error_response("Client non trouvé", 404)
            
            # Vérifier les doublons
            existing_payment = request.env['account.payment'].search([
                ('ref', '=', data.get('ref')),
                ('origin', '=', data.get('origin'))
            ])
            if existing_payment:
                return APIHelper.error_response("Paiement en double", 409)
            
            # Créer le paiement
            payment_vals = {
                'partner_id': client.id,
                'amount': data.get('amount'),
                'date': data.get('date'),
                'payment_type': data.get('payment_type', 'inbound'),
                'partner_type': 'customer',
                'journal_id': data.get('journal_id'),
                'payment_method_line_id': data.get('payment_method_line_id'),
                'ref': data.get('ref'),
                'origin': data.get('origin'),
            }
            
            payment = request.env['account.payment'].create(payment_vals)
            
            return APIHelper.json_response({
                'id': payment.id,
                'name': payment.name,
                'message': 'Paiement enregistré avec succès'
            }, 201)
            
        except werkzeug.exceptions.Unauthorized as e:
            return APIHelper.error_response(str(e), 401)
        except Exception as e:
            _logger.error(f"Erreur lors de la création du paiement: {e}")
            return APIHelper.error_response("Erreur lors de la création", 400)
    
    @http.route('/paiements/<string:ref>', type='http', auth='none', methods=['GET'], csrf=False)
    def get_paiement(self, ref):
        try:
            session_id = request.httprequest.headers.get('session_id')
            APIHelper.validate_session(session_id)
            
            origin = request.httprequest.args.get('origin')
            
            domain = [('ref', '=', ref)]
            if origin:
                domain.append(('origin', '=', origin))
            
            payment = request.env['account.payment'].search(domain)
            
            if not payment:
                return APIHelper.error_response("Paiement non trouvé", 404)
            
            payment_data = {
                'id': payment.id,
                'name': payment.name,
                'partner_name': payment.partner_id.name,
                'num_rccm': payment.partner_id.num_rccm,
                'amount': payment.amount,
                'date': payment.date,
                'payment_type': payment.payment_type,
                'state': payment.state,
                'ref': payment.ref,
                'origin': payment.origin,
                'journal_name': payment.journal_id.name,
                'payment_method': payment.payment_method_line_id.name,
            }
            
            return APIHelper.json_response(payment_data)
            
        except werkzeug.exceptions.Unauthorized as e:
            return APIHelper.error_response(str(e), 401)
        except Exception as e:
            _logger.error(f"Erreur lors de la récupération du paiement: {e}")
            return APIHelper.error_response("Erreur serveur", 500)
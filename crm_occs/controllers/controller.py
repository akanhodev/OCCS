import json
import logging
import uuid
from datetime import datetime, timedelta
from functools import wraps
from werkzeug.exceptions import BadRequest, Unauthorized, NotFound, Conflict
from odoo import http, fields, models, api
from odoo.http import request
from odoo.exceptions import ValidationError, AccessDenied

_logger = logging.getLogger(__name__)

class SessionManager:
    """Gestionnaire de sessions personnalisé pour l'API REST"""
    
    def __init__(self):
        self.sessions = {}
        self.session_timeout = 3600
    
    def create_session(self, uid, db_name):
        """Crée une nouvelle session"""
        session_id = str(uuid.uuid4())
        expiration = datetime.now() + timedelta(seconds=self.session_timeout)
        
        self.sessions[session_id] = {
            'uid': uid,
            'db_name': db_name,
            'expiration': expiration,
            'created_at': datetime.now()
        }
        
        return session_id, expiration
    
    def validate_session(self, session_id):
        """Valide une session existante"""
        if session_id not in self.sessions:
            return False
        
        session = self.sessions[session_id]
        if datetime.now() > session['expiration']:
            del self.sessions[session_id]
            return False
        
        return True
    
    def get_session(self, session_id):
        """Récupère les données d'une session"""
        return self.sessions.get(session_id)
    
    def refresh_session(self, session_id):
        """Renouvelle une session"""
        if session_id in self.sessions:
            expiration = datetime.now() + timedelta(seconds=self.session_timeout)
            self.sessions[session_id]['expiration'] = expiration
            return expiration
        return None
    
    def destroy_session(self, session_id):
        """Supprime une session"""
        if session_id in self.sessions:
            del self.sessions[session_id]
            return True
        return False

# Instance globale du gestionnaire de sessions
session_manager = SessionManager()

def require_session(f):
    """Décorateur pour vérifier l'authentification par session"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        session_id = request.httprequest.headers.get('session_id')
        
        if not session_id:
            return http.Response(
                json.dumps({'error': 'Session ID manquant'}),
                content_type='application/json',
                status=401
            )
        
        if not session_manager.validate_session(session_id):
            return http.Response(
                json.dumps({'error': 'Session invalide ou expirée'}),
                content_type='application/json',
                status=401
            )
        
        session_data = session_manager.get_session(session_id)
        request.session.uid = session_data['uid']
        request.session.db = session_data['db_name']
        
        return f(*args, **kwargs)
    
    return decorated_function

class OdooAPIController(http.Controller):
    """Contrôleur principal pour l'API REST Odoo"""
    
    # ==================== AUTHENTIFICATION ====================
    
    @http.route('/api/auth/login', type='json', auth='none', methods=['POST'], csrf=False)
    def login(self, **kwargs):
        _logger.info("Login endpoint called!")
        """Authentification utilisateur"""
        try:
            data = json.loads(request.httprequest.data)
            login = data.get('login')
            password = data.get('password')
            database = data.get('database', request.session.db)
            
            if not login or not password:
                return {'error': 'Login et mot de passe requis'}, 400
            
            # Authentification Odoo
            uid = request.session.authenticate(database, login, password)
            
            if not uid:
                return {'error': 'Identifiants invalides'}, 401
            
            # Création de la session
            session_id, expiration = session_manager.create_session(uid, database)
            
            return {
                'session_id': session_id,
                'uid': uid,
                'expiration': expiration.isoformat()
            }
            
        except Exception as e:
            _logger.error(f"Erreur login: {str(e)}")
            return {'error': 'Erreur interne'}, 500
    
    @http.route('/api/auth/refresh', type='json', auth='none', methods=['POST'], csrf=False)
    def refresh_session(self, **kwargs):
        """Renouvellement de session"""
        try:
            data = json.loads(request.httprequest.data)
            session_id = data.get('session_id')
            
            if not session_id:
                return {'error': 'Session ID requis'}, 400
            
            expiration = session_manager.refresh_session(session_id)
            
            if not expiration:
                return {'error': 'Session invalide'}, 401
            
            return {
                'session_id': session_id,
                'expiration': expiration.isoformat()
            }
            
        except Exception as e:
            _logger.error(f"Erreur refresh: {str(e)}")
            return {'error': 'Erreur interne'}, 500
    
    @http.route('/api/auth/logout', type='json', auth='none', methods=['POST'], csrf=False)
    def logout(self, **kwargs):
        """Déconnexion"""
        try:
            data = json.loads(request.httprequest.data)
            session_id = data.get('session_id')
            
            if not session_id:
                return {'error': 'Session ID requis'}, 400
            
            session_manager.destroy_session(session_id)
            
            return {'message': 'Session fermée'}
            
        except Exception as e:
            _logger.error(f"Erreur logout: {str(e)}")
            return {'error': 'Erreur interne'}, 500
    
    # ==================== CLIENTS ====================
    
    @http.route('/api/clients', type='http', auth='none', methods=['GET'], csrf=False)
    @require_session
    def get_clients(self, **kwargs):
        """Liste des clients B2B avec pagination"""
        try:
            session_id = request.httprequest.headers.get('session_id')
            
            if not session_id:
                return http.Response(
                    json.dumps({'error': 'Session ID requis'}),
                    content_type='application/json',
                    status=400
                )
        
            expiration = session_manager.refresh_session(session_id)
            
            if not expiration:
                return http.Response(
                    json.dumps({'error': 'Session invalide'}),
                    content_type='application/json',
                    status=401
                )
            
            # Récupération des paramètres de pagination
            page = int(request.httprequest.args.get('page', 1))
            per_page = int(request.httprequest.args.get('per_page', 25))
            
            # Validation des paramètres
            if page < 1:
                page = 1
            if per_page < 1 or per_page > 50:
                per_page = 25
            
            # Calcul de l'offset
            offset = (page - 1) * per_page
            
            # Domaine de recherche pour les clients B2B
            domain = [
                ('is_company', '=', True),
                ('customer_rank', '>', 0)
            ]
            
            # Comptage total des clients
            total_clients = request.env['res.partner'].sudo().search_count(domain)
            
            # Récupération des clients avec pagination
            clients = request.env['res.partner'].sudo().search(
                domain,
                offset=offset,
                limit=per_page,
                order='name ASC'
            )
            
            # Construction de la réponse
            result = []
            for client in clients:
                result.append({
                    'id': client.id,
                    'name': client.name,
                    'email': client.email,
                    'phone': client.phone,
                    'numero_rc': client.numero_rc,
                    'vat': client.vat,
                    'city': client.city,
                    'country': client.country_id.name if client.country_id else None
                })
            
            # Calcul des métadonnées de pagination
            total_pages = (total_clients + per_page - 1) // per_page
            has_next = page < total_pages
            has_previous = page > 1
            
            response_data = {
                'data': result,
                'pagination': {
                    'page': page,
                    'per_page': per_page,
                    'total_items': total_clients,
                    'total_pages': total_pages,
                    'has_next': has_next,
                    'has_previous': has_previous
                }
            }
            
            return http.Response(
                json.dumps(response_data),
                content_type='application/json',
                status=200
            )
            
        except ValueError as e:
            _logger.error(f"Erreur paramètres pagination: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Paramètres de pagination invalides'}),
                content_type='application/json',
                status=400
            )
        except Exception as e:
            _logger.error(f"Erreur get_clients: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )
    @http.route('/api/clients', type='http', auth='none', methods=['POST'], csrf=False)
    @require_session
    def create_client(self, **kwargs):
        """Création d'un client B2B avec représentant"""
        try:
            data = json.loads(request.httprequest.data)
            company_data = data.get('company', {})
            representative_data = data.get('representative', {})
            regime_imposition_code = data.get('regime_imposition_code')
            segmentation_code = data.get('segmentation_code')
            legal_stauts_code = data.get('legal_stauts_code')
            
            # Vérification des données obligatoires
            required_company_fields = ['name', 'email', 'phone', 'numero_rc', 'vat' , 'legal_stauts_code' , 'segmentation_code', 'regime_imposition_code']
            for field in required_company_fields:
                if not company_data.get(field):
                    return http.Response(
                        json.dumps({'error': f'Champ obligatoire manquant: {field}'}),
                        content_type='application/json',
                        status=400
                    )
            
            required_representative_fields = ['name',  'email', 'poste', 'title']
            for field in required_representative_fields:
                if not representative_data.get(field):
                    return http.Response(
                        json.dumps({'error': f'Champ obligatoire manquant: {field}'}),
                        content_type='application/json',
                        status=400
                    )
            code_regime = request.env['res.regime.imposition'].sudo().search([('code', '=', company_data['regime_imposition_code'])])
            if not code_regime:
                return http.Response(
                    json.dumps({'error': f'Code régime d\'imposition invalide: {company_data["regime_imposition_code"]}'}),
                    content_type='application/json',
                    status=400
                )
            code_segmentation = request.env['res.segmentation'].sudo().search([('code', '=', company_data['segmentation_code'])])
            if not code_segmentation:
                return http.Response(
                    json.dumps({'error': f'Code segmentation invalide: {company_data["segmentation_code"]}'}),
                    content_type='application/json',
                    status=400
                )
            legal_status = request.env['legal.status'].sudo().search([('code', '=', company_data['legal_stauts_code'])])
            if not legal_status:
                return http.Response(
                    json.dumps({'error': f'Code statut légal invalide: {company_data["legal_stauts_code"]}'}),
                    content_type='application/json',
                    status=400
                )
            
            # Vérification unicité RCCM
            existing_client = request.env['res.partner'].sudo().search([
                ('numero_rc', '=', company_data['numero_rc'])
                
            ])
            _logger.info(f"existing_client: {existing_client}")
            if existing_client:
                return http.Response(
                    json.dumps({'error': 'Client avec ce RCCM existe déjà'}),
                    content_type='application/json',
                    status=409
                )
            
            # Création du client entreprise
            client_vals = {
                'name': company_data['name'],
                'email': company_data['email'],
                'phone': company_data['phone'],
                'mobile': company_data.get('mobile'),
                'website': company_data.get('website'),
                'numero_rc': company_data['numero_rc'],
                'vat': company_data['vat'],
                'street': company_data.get('street'),
                'city': company_data.get('city'),
                'country_id': request.env['res.country'].sudo().search([('name', '=', company_data.get('country'))]).id if company_data.get('country') else None,
                'is_company': True,
                'customer_rank': 1,
                
                'regime_imposition_id' : request.env['res.regime.imposition'].sudo().search([('code', '=', company_data['regime_imposition_code'])]).id if company_data.get('regime_imposition_code') else None,
                'legal_status_id': request.env['legal.status'].sudo().search([('code', '=', company_data['legal_stauts_code'])]).id if company_data.get('legal_stauts_code') else None,
                'segmentation_id': request.env['res.segmentation'].sudo().search([('code', '=', company_data['segmentation_code'])]).id if company_data.get('segmentation_code') else None,
            }
            
            client = request.env['res.partner'].sudo().create(client_vals)
            _logger.info(f"Client créé: {client}")
            
            
            # Création du représentant
            if representative_data:
                representative_vals = {
                    'name': representative_data['name'],
                    'email': representative_data['email'],
                    'phone': representative_data.get('phone'),
                    'mobile': representative_data.get('mobile'),
                    'function': representative_data.get('function'),
                    'title': request.env['res.partner.title'].sudo().search([('name', '=', representative_data['title'].capitalize())]).id if representative_data.get('title') else None,
                    'parent_id': client.id,
                    'is_company': False
                }
                
                request.env['res.partner'].sudo().create(representative_vals)
            
            return http.Response(
                json.dumps({'message': 'Client créé avec succès', 'client_id': client.id}),
                content_type='application/json',
                status=200
            )
            
        except Exception as e:
            _logger.error(f"Erreur create_client: {str(e)}")
            
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                status=500,
                content_type='application/json'
            )
    
    @http.route('/api/clients/<string:numero_rc>', type='http', auth='none', methods=['GET'], csrf=False)
    @require_session
    def get_client(self, numero_rc, **kwargs):
        """Détail d'un client B2B"""
        try:
            client = request.env['res.partner'].sudo().search([
                ('numero_rc', '=', numero_rc),
                ('is_company', '=', True)
            ])
            
            if not client:
                return http.Response(
                    json.dumps({'error': 'Client non trouvé'}),
                    content_type='application/json',
                    status=404
                )
            
            # Récupération des représentants
            representatives = request.env['res.partner'].sudo().search([
                ('parent_id', '=', client.id),
                ('is_company', '=', False)
            ])
            
            result = {
                'id': client.id,
                'name': client.name,
                'email': client.email,
                'phone': client.phone,
                'mobile': client.mobile,
                'website': client.website,
                'numero_rc': client.numero_rc,
                'vat': client.vat,
                'street': client.street,
                'city': client.city,
                'country': client.country_id.name if client.country_id else None,
                'legal_stauts_code' : client.legal_status_id.code if client.legal_status_id else None,
                'segmentation_code': client.segmentation_id.code if client.segmentation_id else None,
                'regime_imposition_code': client.regime_imposition_id.code if client.regime_imposition_id else None,
                'representatives': [
                    {
                        'name': rep.name,
                        'email': rep.email,
                        'phone': rep.phone,
                        'mobile': rep.mobile,
                        'function': rep.function,
                        'title': request.env['res.partner.title'].sudo().search([('id', '=', rep.title.id)]).name if rep.title else None
                    } for rep in representatives
                ]
            }
            
            return http.Response(
                json.dumps(result),
                content_type='application/json',
                status=200
            )
            
        except Exception as e:
            _logger.error(f"Erreur get_client: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )
    @http.route('/api/clients/<string:numero_rc>', type='http', auth='none', methods=['PUT'], csrf=False)
    @require_session
    def update_client(self, numero_rc, **kwargs):
        """Mise à jour d'un client B2B"""
        try:
            client = request.env['res.partner'].sudo().search([
                ('numero_rc', '=', numero_rc),
                ('is_company', '=', True)
            ], limit=1)

            if not client:
                return http.Response(
                    json.dumps({'error': 'Client non trouvé'}),
                    content_type='application/json',
                    status=404
                )

            data = json.loads(request.httprequest.data)
            
            # Validation des codes de référence si présents
            if 'regime_imposition_code' in data:
                code_regime = request.env['res.regime.imposition'].sudo().search([('code', '=', data['regime_imposition_code'])])
                if not code_regime:
                    return http.Response(
                        json.dumps({'error': f'Code régime d\'imposition invalide: {data["regime_imposition_code"]}'}),
                        content_type='application/json',
                        status=400
                    )
            
            if 'segmentation_code' in data:
                code_segmentation = request.env['res.segmentation'].sudo().search([('code', '=', data['segmentation_code'])])
                if not code_segmentation:
                    return http.Response(
                        json.dumps({'error': f'Code segmentation invalide: {data["segmentation_code"]}'}),
                        content_type='application/json',
                        status=400
                    )
            
            if 'legal_stauts_code' in data:
                legal_status = request.env['legal.status'].sudo().search([('code', '=', data['legal_stauts_code'])])
                if not legal_status:
                    return http.Response(
                        json.dumps({'error': f'Code statut légal invalide: {data["legal_stauts_code"]}'}),
                        content_type='application/json',
                        status=400
                    )

            # Préparation des valeurs de mise à jour
            update_vals = {}
            
            # Champs directs
            allowed_direct_fields = ['email', 'phone', 'website', 'mobile', 'numero_rc', 'vat']
            for field in allowed_direct_fields:
                if field in data:
                    update_vals[field] = data[field]
            
            # Gestion des champs de référence avec conversion des codes en IDs
            if 'regime_imposition_code' in data:
                regime_id = request.env['res.regime.imposition'].sudo().search([('code', '=', data['regime_imposition_code'])]).id
                update_vals['regime_imposition_id'] = regime_id
            
            if 'segmentation_code' in data:
                segmentation_id = request.env['res.segmentation'].sudo().search([('code', '=', data['segmentation_code'])]).id
                update_vals['segmentation_id'] = segmentation_id
            
            if 'legal_stauts_code' in data:
                legal_status_id = request.env['legal.status'].sudo().search([('code', '=', data['legal_stauts_code'])]).id
                update_vals['legal_status_id'] = legal_status_id

            if not update_vals:
                return http.Response(
                    json.dumps({'error': 'Aucune donnée à mettre à jour'}),
                    content_type='application/json',
                    status=400
                )

            client.write(update_vals)
            _logger.info(f"Client mis à jour: {client} avec les valeurs: {update_vals}")

            # Préparation des données de retour avec les valeurs mises à jour
            updated_data = {
                'message': 'Client mis à jour avec succès',
                'client_id': client.id,
                'updated_fields': {}
            }
            
            # Récupération des valeurs actuelles après mise à jour
            for field in ['email', 'phone', 'website', 'mobile', 'numero_rc', 'vat']:
                if field in data:
                    updated_data['updated_fields'][field] = getattr(client, field)
            
            # Récupération des codes de référence mis à jour
            if 'regime_imposition_code' in data:
                updated_data['updated_fields']['regime_imposition_code'] = client.regime_imposition_id.code if client.regime_imposition_id else None
                updated_data['updated_fields']['regime_imposition_name'] = client.regime_imposition_id.name if client.regime_imposition_id else None
            
            if 'segmentation_code' in data:
                updated_data['updated_fields']['segmentation_code'] = client.segmentation_id.code if client.segmentation_id else None
                updated_data['updated_fields']['segmentation_name'] = client.segmentation_id.name if client.segmentation_id else None
            
            if 'legal_stauts_code' in data:
                updated_data['updated_fields']['legal_stauts_code'] = client.legal_status_id.code if client.legal_status_id else None
                updated_data['updated_fields']['legal_status_name'] = client.legal_status_id.name if client.legal_status_id else None

            return http.Response(
                json.dumps(updated_data),
                content_type='application/json',
                status=200
            )
        except Exception as e:
            _logger.error(f"Erreur update_client: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )
    @http.route('/api/clients/<string:numero_rc>', type='http', auth='none', methods=['DELETE'], csrf=False)
    @require_session
    def delete_client(self, numero_rc, **kwargs):
        """Suppression d’un client B2B"""
        try:
            client = request.env['res.partner'].sudo().search([
                ('numero_rc', '=', numero_rc),
                ('is_company', '=', True)
            ], limit=1)

            if not client:
                return http.Response(
                    json.dumps({'error': 'Client non trouvé'}),
                    content_type='application/json',
                    status=404
                )

            # Sauvegarder le nom AVANT la suppression
            client_name = client.name

            # Supprimer les représentants liés
            representatives = request.env['res.partner'].sudo().search([
                ('parent_id', '=', client.id),
                ('is_company', '=', False)
            ])
            representatives.unlink()

            # Supprimer le client
            client.unlink()

            return http.Response(
                json.dumps({'message': f'Client {client_name} supprimé avec succès'}),
                content_type='application/json',
                status=200
            )

        except Exception as e:
            _logger.error(f"Erreur delete_client: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )


    # ==================== ABONNEMENTS ====================
    
    @http.route('/api/abonnements', type='http', auth='public', methods=['POST'], csrf=False)
    @require_session
    def create_subscription(self, **kwargs):
        """Création d'un abonnement avec plusieurs lignes"""
        try:
            data = json.loads(request.httprequest.data)

            required_fields = [
                'numero_rc', 'date_order', 'start_date', 'code_plan',
                 'type_prestation', 'code_payement_term',
                'code_journal', 'reference_abonnement', 'lines'
            ]
            company = request.env['res.company'].sudo().search([], limit=1)
            for field in required_fields:
                if field not in data:
                    return http.Response(
                        json.dumps({'error': f'Champ obligatoire manquant : {field}'}),
                        content_type='application/json',
                        status=400
                    )

            # Recherche du client
            client = request.env['res.partner'].sudo().search([
                ('numero_rc', '=', data['numero_rc'])
            ], limit=1)
            if not client:
                return http.Response(
                    json.dumps({'error': 'Client non trouvé'}),
                    content_type='application/json',
                    status=404
                )

            # Vérification des données liées
            journal = request.env['account.journal'].sudo().search([
                ('code', '=', data['code_journal'])
            ], limit=1)
            if not journal:
                return http.Response(
                    json.dumps({'error': 'Journal non trouvé'}),
                    content_type='application/json',
                    status=400
                )

            plan = request.env['sale.subscription.plan'].sudo().search([
                ('x_studio_code', '=', data['code_plan'])
            ], limit=1)
            if not plan:
                return http.Response(
                    json.dumps({'error': 'Plan non trouvé'}),
                    content_type='application/json',
                    status=400
                )

            pay_term = request.env['account.payment.term'].sudo().search([
                ('code_payement_term', '=', data['code_payement_term'])
            ], limit=1)
            if not pay_term:
                return http.Response(
                    json.dumps({'error': 'Condition de paiement invalide'}),
                    content_type='application/json',
                    status=400
                )
            domaine_id = request.env['domaine.business'].sudo().search([('code', '=', data.get('code_domaine'))])
            if not domaine_id:
                return http.Response(
                    json.dumps({'error': f'Code domaine d\'activité invalide: {data.get("code_domaine")}' }),
                    content_type='application/json',
                    status=400
                )
                
                
            # Étape 1 : Préparer les lignes et vérifier les produits
            order_lines = []
            has_recurrent_product = False

            for line in data['lines']:
                product = request.env['product.product'].sudo().search([
                    ('default_code', '=', line['ref_product'])
                ], limit=1)

                if not product:
                    return http.Response(
                        json.dumps({'error': f"Produit non trouvé : {line['ref_product']}"}),
                        content_type='application/json',
                        status=400
                    )

                if product.recurring_invoice:
                    has_recurrent_product = True

                order_lines.append({
                    'product_id': product.id,
                    'product_uom_qty': line['product_uom_quantity'],
                    'price_unit': line['price_unit']
                })

            # Étape 2 : refuser si aucun produit récurrent
            if not has_recurrent_product:
                return http.Response(
                    json.dumps({'error': "Vous devez inclure au moins un produit récurrent pour utiliser un plan d'abonnement."}),
                    content_type='application/json',
                    status=400
                )

            # Étape 3 : créer l’abonnement (sale.order)
            subscription_vals = {
                'partner_id': client.id,
                'company_id': company.id,
                'date_order': data['date_order'],
                'start_date': data['start_date'],
                'plan_id': plan.id,
                'payment_term_id': pay_term.id,
                'journal_id': journal.id,
                'domaine_id': domaine_id.id,
                'type_of_offer': data['type_prestation'],
                'origin': data['reference_abonnement'],
            }

            subscription = request.env['sale.order'].sudo().create(subscription_vals)

            # Étape 4 : Ajouter les lignes
            for line in order_lines:
                line['order_id'] = subscription.id
                request.env['sale.order.line'].sudo().create(line)

            # Étape 5 : Confirmer
            subscription.action_confirm()
            return http.Response(
                json.dumps({'message': 'Abonnement créé avec succès', 'order_id': subscription.id}),
                content_type='application/json',
                status=201
            )

        except Exception as e:
            _logger.error(f"[Abonnement] Erreur : {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )
    @http.route('/api/abonnements/<string:reference_abonnement>', type='http', auth='none', methods=['GET'], csrf=False)
    @require_session
    def get_subscription(self, reference_abonnement, **kwargs):
        try:
            subscription = request.env['sale.order'].sudo().search([
                ('origin', '=', reference_abonnement)
            ], limit=1)

            if not subscription:
                return http.Response(
                    json.dumps({'error': 'Abonnement non trouvé'}),
                    content_type='application/json',
                    status=404
                )

            lines = [{
                'product': line.product_id.name,
                'ref_product': line.product_id.default_code,
                'quantity': line.product_uom_qty,
                'price_unit': line.price_unit,
            } for line in subscription.order_line ]

            result = {
                'client': subscription.partner_id.name,
                'date_order': subscription.date_order,
                'start_date': subscription.start_date,
                # 'recurring_next_date': subscription.recurring_next_date,
                'journal': subscription.journal_id.name,
                'plan': subscription.plan_id.name,
                'type_prestation': subscription.type_of_offer,
                'reference_abonnement': subscription.origin,
                'lines': lines
            }

            return http.Response(
                json.dumps(result, default=str),
                content_type='application/json',
                status=200
            )

        except Exception as e:
            _logger.error(f"[GET abonnement] Erreur : {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )
    @http.route('/api/abonnements/<string:reference_abonnement>', type='http', auth='public', methods=['PUT'], csrf=False)
    @require_session
    def update_subscription(self, reference_abonnement, **kwargs):
        try:
            data = json.loads(request.httprequest.data)

            # Use 'sale.order' instead of 'sale.subscription' to match your GET method
            subscription = request.env['sale.order'].sudo().search([
                ('origin', '=', reference_abonnement)
            ], limit=1)

            if not subscription:
                return http.Response(
                    json.dumps({'error': 'Abonnement introuvable'}),
                    content_type='application/json',
                    status=404
                )

            # First, update subscription lines (must be done before updating plan)
            if 'lines' in data:
                # Remove existing lines (use correct field name)
                subscription.order_line.sudo().unlink()

                # Create new lines
                for line in data['lines']:
                    product = request.env['product.product'].sudo().search([
                        ('default_code', '=', line['ref_product'])
                    ], limit=1)
                    if not product:
                        return http.Response(
                            json.dumps({'error': f'Produit non trouvé: {line["ref_product"]}'}),
                            content_type='application/json',
                            status=400
                        )
                    
                    # Check if product is recurring - REQUIRED for subscription plans
                    if not hasattr(product, 'recurring_invoice') or not product.recurring_invoice:
                        return http.Response(
                            json.dumps({'error': f"Le produit '{line['ref_product']}' n'est pas récurrent. Activez l'option 'Facturé de manière récurrente' avant d'assigner un plan d'abonnement."}),
                            content_type='application/json',
                            status=400
                        )
                    
                    # Create sale order line instead of subscription line
                    request.env['sale.order.line'].sudo().create({
                        'order_id': subscription.id,
                        'product_id': product.id,
                        'product_uom_qty': line.get('product_uom_quantity', line.get('quantity', 1)),
                        'price_unit': line['price_unit'],
                    })

            return http.Response(
                json.dumps({'message': 'Abonnement mis à jour'}),
                content_type='application/json',
                status=200
            )

        except json.JSONDecodeError:
            return http.Response(
                json.dumps({'error': 'Format JSON invalide'}),
                content_type='application/json',
                status=400
            )
        except Exception as e:
            _logger.error(f"[PUT abonnement] Erreur : {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )
       
       
    @http.route('/api/abonnements/<string:reference_abonnement>', type='http', auth='public', methods=['DELETE'], csrf=False)
    @require_session
    def delete_subscription(self, reference_abonnement, **kwargs):
        try:
            # Recherche de l'abonnement par référence (origin)
            subscription = request.env['sale.order'].sudo().search([
                ('origin', '=', reference_abonnement)
            ], limit=1)

            if not subscription or not subscription.exists():
                return http.Response(
                json.dumps({'error': 'Abonnement introuvable Ou supprimé'}),
                content_type='application/json',
                status=404
            )

            # Ne supprimer que les abonnements non validés par exemple
            if subscription.state != 'draft':
                return http.Response(
                    json.dumps({'error': 'Seuls les abonnements en brouillon peuvent être supprimés.'}),
                    content_type='application/json',
                    status=400
                )

            # Suppression
            subscription.sudo().unlink()

            return http.Response(
                f'L\abonnement {subscription.origin} a été supprimé avec succès.', 
                status=204
            )

        except Exception as e:
            _logger.error(f"[DELETE abonnement] Erreur : {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )

    
       # ==================== FACTURES ====================
    @http.route('/api/factures', type='http', auth='none', methods=['GET'], csrf=False)
    @require_session
    def get_invoices(self, **kwargs):
        """Liste des factures client"""
        try:
            invoices = request.env['account.move'].sudo().search([('move_type', '=', 'out_invoice') , ('state', '=', 'posted')])
            
            result = []
            for invoice in invoices:
                result.append({
                    'id': invoice.id,
                    'reference_interne': invoice.name,
                    'ref': invoice.ref,
                    'type_facture': invoice.type_impression,
                    'partner_name': invoice.partner_id.name,
                    'journal_id': invoice.journal_id.name,
                    'invoice_lines': [
                        {   'produit_id': line.product_id.name,
                            'ref_product': line.product_id.default_code,
                            'product_uom_quantity': line.quantity,
                            'price_unit': line.price_unit,
                            'description': line.name
                        } for line in invoice.invoice_line_ids
                    ]
                })
            
            return http.Response(
                json.dumps(result),
                content_type='application/json',
                status=200
            )
            
        except Exception as e:
            _logger.error(f"Erreur get_invoices: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )
    
    @http.route('/api/factures', type='http', auth='public', methods=['POST'], csrf=False)
    @require_session
    def create_invoice(self, **kwargs):
        """Création d'une facture client"""
        try:
            data = json.loads(request.httprequest.data)
            company = request.env['res.company'].sudo().search([], limit=1)
            
            # Vérification client
            client = request.env['res.partner'].sudo().search([
                ('numero_rc', '=', data['numero_rc'])
            ])
            if not client:
                return http.Response(
                    json.dumps({'error': 'Client non trouvé'}),
                    content_type='application/json',
                    status=404
                )
            code_domaine = request.env['domaine.business'].sudo().search([('code', '=', data.get('code_domaine'))])
            if not code_domaine:
                return http.Response(
                    json.dumps({'error': f'Code domaine d\'activité invalide: {data.get("code_domaine")}' }),
                    content_type='application/json',
                    status=400
                )
            code_journal = request.env['account.journal'].sudo().search([('code', '=', data['code_journal']),])
            if not code_journal:
                return http.Response(
                    json.dumps({'error': f"Journal avec le code '{data['code_journal']}' non trouvé ou n'est pas actif."}),
                    content_type='application/json',
                    status=404
                )
            
            # Création de la facture
            invoice_vals = {
                'partner_id': client.id,
                'company_id': company.id,
                'move_type': 'out_invoice',
                'invoice_date': data['invoice_date'],
                'journal_id': code_journal.id,
                'reference_facture': data.get('reference_facture', ''),
                'domaine_id': code_domaine.id,
                'origin': data.get('origin'),
                'invoice_line_ids': []
            }
            
            # Ajout des lignes
            for line_data in data.get('invoice_lines', []):
                product = request.env['product.product'].sudo().search([
                    ('default_code', '=', line_data['ref_product'])
                ])
                
                
                if not product:
                    # Gestion du cas où le produit n'est pas trouvé
                    return http.Response(
                        json.dumps({'error': f'Produit non trouvé: {line_data["ref_product"]}'}),
                        content_type='application/json',
                        status=404
                    )
                elif len(product) > 1:
                    # Gestion du cas où plusieurs produits ont la même référence
                    product_ids = [str(p.id) for p in product]
                    return http.Response(
                        json.dumps({
                            'error': f'Plusieurs produits trouvés pour la référence: {line_data["ref_product"]}',
                            'details': f'IDs trouvés: {", ".join(product_ids)}. Veuillez vérifier l\'unicité des références produits.'
                        }),
                        content_type='application/json',
                        status=409  # 409 Conflict pour indiquer un conflit de données
                    )
                else:
                    line_vals = (0, 0, {
                        'product_id': product.id,
                        'name': line_data.get('description', product.name),
                        'quantity': line_data['product_uom_quantity'],
                        'price_unit': line_data['price_unit']
                    })
                    
                    invoice_vals['invoice_line_ids'].append(line_vals)
            
            invoice = request.env['account.move'].sudo().create(invoice_vals)
            invoice.action_post()
            
            
            return http.Response(
                json.dumps({
                    'message': 'Facture créée et comptabilisée',
                    'invoice': {
                        'id': invoice.id,
                        'name': invoice.name,
                        'state': invoice.state,
                        'invoice_date': invoice.invoice_date.strftime('%Y-%m-%d') if invoice.invoice_date else None,
                        'amount_untaxed': invoice.amount_untaxed,
                        'amount_tax': invoice.amount_tax,
                        'amount_total': invoice.amount_total,
                        'origin': invoice.origin,
                        'reference_facture': invoice.reference_facture,
                        'partner': {
                            'id': invoice.partner_id.id,
                            'name': invoice.partner_id.name,
                            'numero_rc': invoice.partner_id.numero_rc
                        },
                        'invoice_lines': [
                            {
                                'product_id': line.product_id.id,
                                'product_name': line.product_id.name,
                                'description': line.name,
                                'quantity': line.quantity,
                                'price_unit': line.price_unit,
                                'subtotal': line.price_subtotal
                            }
                            for line in invoice.invoice_line_ids
                        ]
                    }
                }),
                content_type='application/json',
                status=200
            )

            
            
        except Exception as e:
            _logger.error(f"Erreur create_invoice: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )
    
    
    @http.route('/api/factures/<string:reference_facture>', type='http', auth='none', methods=['GET'], csrf=False)
    @require_session
    def get_invoice(self, reference_facture, **kwargs):
        """Récupération des détails d'une facture par référence"""
        try:
            # Recherche de la facture par référence/nom
            invoice = request.env['account.move'].sudo().search([
                ('reference_facture', '=', reference_facture),
                ('move_type', '=', 'out_invoice'),
                ('state', '=', 'posted')
            ], limit=1)
            
            if not invoice:
                return http.Response(
                    json.dumps({'error': 'Facture non trouvée'}),
                    content_type='application/json',
                    status=404
                )
            
            # Préparation des données de la facture
            invoice_data = {
                'id': invoice.id,
                'ref': invoice.ref,
                'reference_interne': invoice.name,
                'reference_facture': invoice.reference_facture,
                'origin': invoice.origin,
                'partner_id': invoice.partner_id.id,
                'partner_name': invoice.partner_id.name,
                'numero_rc': invoice.partner_id.numero_rc,
                'invoice_date': invoice.invoice_date.strftime('%Y-%m-%d') if invoice.invoice_date else None,
                'amount_untaxed': invoice.amount_untaxed,
                'amount_tax': invoice.amount_tax,
                'amount_total': invoice.amount_total,
                'state': invoice.state,
                'invoice_origin': invoice.invoice_origin,
                'journal_id': invoice.journal_id.id,
                'journal_name': invoice.journal_id.name,
                'currency': invoice.currency_id.name,
                'invoice_lines': []
            }
            
            # Ajout des lignes de facture
            for line in invoice.invoice_line_ids:
                if line.product_id:  # Ignorer les lignes sans produit
                    line_data = {
                        'id': line.id,
                        'product_id': line.product_id.id,
                        'product_name': line.product_id.name,
                        'ref_product': line.product_id.default_code,
                        'description': line.name,
                        'quantity': line.quantity,
                        'price_unit': line.price_unit,
                        'price_subtotal': line.price_subtotal,
                        'price_total': line.price_total
                    }
                    invoice_data['invoice_lines'].append(line_data)
            
            return http.Response(
                json.dumps(invoice_data),
                content_type='application/json',
                status=200
            )
            
        except Exception as e:
            _logger.error(f"Erreur get_invoice: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )
            
    @http.route('/api/factures/<string:reference_facture>', type='http', auth='user', methods=['PUT'], csrf=False)
    @require_session
    def update_invoice(self, reference_facture, **kwargs):
        """Mise à jour d'une facture comptabilisée"""
        try:
            data = json.loads(request.httprequest.data)
            
            # Vérifier que l'utilisateur est connecté
            if not request.env.user or request.env.user._is_public():
                return http.Response(
                    json.dumps({'error': 'Authentification requise'}),
                    content_type='application/json',
                    status=401
                )
            
            # Recherche de la facture par référence
            invoice = request.env['account.move'].sudo().search([
                ('reference_facture', '=', reference_facture),
                ('move_type', '=', 'out_invoice'),
            ], limit=1)
            
            if not invoice:
                return http.Response(
                    json.dumps({'error': 'Facture non trouvée'}),
                    content_type='application/json',
                    status=404
                )
            
            # Remettre en brouillon si nécessaire
            if invoice.state != 'draft':
                try:
                    invoice.button_draft()
                except Exception as e:
                    # Si on ne peut pas remettre en brouillon, essayer de forcer
                    invoice.write({'state': 'draft'})
            
            # Préparation des données de mise à jour
            update_vals = {}
            
            if 'reference_facture' in data:
                update_vals['reference_facture'] = data['reference_facture']
                
            if 'origin' in data:
                update_vals['origin'] = data['origin']
                
            if 'invoice_date' in data:
                update_vals['invoice_date'] = data['invoice_date']
                
            if 'code_journal' in data:
                journal = request.env['account.journal'].sudo().search([
                    ('code_journal', '=', data['code_journal']),
                    ('type', '=', 'sale'),
                ], limit=1)
                if not journal:
                    return http.Response(
                        json.dumps({'error': f"Journal ID {data['code_journal']} non trouvé ou n'est pas un journal de vente. Utilisez un journal de type 'vente(sale)' et actif."}),
                        content_type='application/json',
                        status=404
                    )
                update_vals['journal_id'] = journal.id
                
            if 'code_domaine' in data:
                domaine = request.env['domaine.business'].sudo().search([
                    ('code', '=', data['code_domaine'])
                ], limit=1)
                if not domaine:
                    return http.Response(
                        json.dumps({'error': f'Code domaine d\'activité invalide: {data["code_domaine"]}'}),
                        content_type='application/json',
                        status=400
                    )
                update_vals['domaine_id'] = domaine.id
            
            # Mise à jour des lignes de facture si nécessaire
            if 'invoice_lines' in data:
                # Supprimer les anciennes lignes
                if invoice.invoice_line_ids:
                    invoice.invoice_line_ids.unlink()
                
                # Ajouter les nouvelles lignes
                new_lines = []
                for line_data in data['invoice_lines']:
                    product = request.env['product.product'].sudo().search([
                        ('default_code', '=', line_data['ref_product'])
                    ], limit=1)
                    
                    if not product:
                        return http.Response(
                            json.dumps({'error': f"Produit avec la référence '{line_data['ref_product']}' non trouvé"}),
                            content_type='application/json',
                            status=404
                        )
                    
                    line_vals = (0, 0, {
                        'product_id': product.id,
                        'name': line_data.get('description', product.name),
                        'quantity': line_data['product_uom_quantity'],
                        'price_unit': line_data['price_unit']
                    })
                    new_lines.append(line_vals)
                
                if new_lines:
                    update_vals['invoice_line_ids'] = new_lines
            
            # Mise à jour de la facture
            if update_vals:
                invoice.write(update_vals)
            
            # Valider la facture si elle était en brouillon
            if invoice.state == 'draft':
                try:
                    invoice.action_post()
                except Exception as e:
                    _logger.warning(f"Impossible de valider la facture {invoice.name}: {str(e)}")
                    # Continuer même si la validation échoue
            
            return http.Response(
                json.dumps({
                    'message': 'Facture mise à jour avec succès',
                    'invoice_id': invoice.id,
                    'name': invoice.name,
                    'state': invoice.state
                }),
                content_type='application/json',
                status=200
            )
            
        except json.JSONDecodeError:
            return http.Response(
                json.dumps({'error': 'Format JSON invalide'}),
                content_type='application/json',
                status=400
            )
        except Exception as e:
            _logger.error(f"Erreur update_invoice: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne du serveur'}),
                content_type='application/json',
                status=500
            )
    @http.route('/api/factures/<string:reference_facture>', type='http', auth='none', methods=['DELETE'], csrf=False)
    @require_session
    def delete_invoice(self, reference_facture, **kwargs):
        """Suppression d'une facture non comptabilisée"""
        try:
            # Recherche de la facture par reférence
            invoice = request.env['account.move'].sudo().search([
                ('reference_facture', '=', reference_facture),
                ('move_type', '=', 'out_invoice'),
            ], limit=1)
            
            if not invoice:
                return http.Response(
                    json.dumps({'error': 'Facture non trouvée'}),
                    content_type='application/json',
                    status=404
                )
            if invoice.state != 'draft':
                invoice.write({'state': 'draft'})
            invoice_id = invoice.id
            invoice.unlink()
            return http.Response(
                json.dumps({
                    'message': f'Facture #{invoice_id} supprimée avec succès'
                }),
                content_type='application/json',
                status=200
            )
            
        except Exception as e:
            _logger.error(f"Erreur delete_invoice: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )
    # ==================== PAIEMENTS ====================
    @http.route('/api/paiements', type='http', auth='none', methods=['GET'], csrf=False)
    @require_session
    def get_payments(self, **kwargs):
        """Liste des paiements client"""
        try:
            payments = request.env['account.payment'].sudo().search([('state', '=', 'posted')])
            
            result = []
            for payment in payments:
                result.append({
                    'id': payment.id,
                    'ref': payment.ref,
                    'reference_paiement': payment.reference_paiement if payment.reference_paiement else "",
                    'reference_facture': payment.reference_facture if payment.reference_facture else "",
                    'amount': payment.amount,
                    'date': payment.date.isoformat(),
                    'partner_name': payment.partner_id.name,
                    'journal_id': payment.journal_id.name,
                    'payment_type': payment.payment_type,
                })
            
            return http.Response(
                json.dumps(result),
                content_type='application/json',
                status=200
            )
            
        except Exception as e:
            _logger.error(f"Erreur get_payments: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )
    
    
    
    @http.route('/api/paiements', type='http', auth='none', methods=['POST'], csrf=False)
    @require_session
    def create_payment(self, **kwargs):
        """Enregistrement d'un paiement client"""
        try:
            data = json.loads(request.httprequest.data)
            
            company = request.env['res.company'].sudo().search([], limit=1)

            
            required_company_fields = ['numero_rc', 'amount', 'date', 'code_journal', 'payment_type', 'ref', 'reference_paiement' , 'reference_facture']
            for field in required_company_fields:
                if not data.get(field):
                    return http.Response(
                        json.dumps({'error': f'Champ obligatoire manquant: {field}'}),
                        content_type='application/json',
                        status=400
                    )
            # Vérifier que 'numero_rc' est présent
            numero_rc = data.get('numero_rc')
            if not numero_rc:
                return http.Response(
                    json.dumps({'error': "'numero_rc' est requis dans les données."}),
                    content_type='application/json',
                    status=400
                )
                
            # Vérification client
            client = request.env['res.partner'].sudo().search([
                    ('numero_rc', '=', data['numero_rc'])
                ], limit=1)
            if not client:
                return http.Response(
                    json.dumps({'error': 'Client non trouvé ou ne contient de Registre de commerce'}),
                    content_type='application/json',
                    status=404
                )
            code_journal = request.env['account.journal'].sudo().search([('code', '=', data['code_journal']),])
            if not code_journal:
                return http.Response(
                    json.dumps({'error': f"Journal avec le code '{data['code_journal']}' non trouvé ou n'est pas actif."}),
                    content_type='application/json',
                    status=404
                )
            reference_paiement = request.env['account.payment'].sudo().search([
                    ('reference_paiement', '=', data['reference_paiement'])
                ], limit=1)
            if  reference_paiement:
                return http.Response(
                    json.dumps({'error': 'Reference Paiement déjà utilisé'}),
                    content_type='application/json',
                    status=404
                )
            reference_facture = request.env['account.move'].sudo().search([
                    ('reference_facture', '=', data['reference_facture'])
                ], limit=1)
            if not reference_facture:
                return http.Response(
                    json.dumps({'error': 'Reference Facture non trouvé'}),
                    content_type='application/json',
                    status=404
                )
                
            _logger.info(f"client: {client.id}")
            
            # Création du paiement
            payment_vals = {
                "partner_id": client.id,
                'company_id':  company.id,
                'amount': data['amount'],
                'reference_paiement': data['reference_paiement'],
                'ref': data['ref'],
                'date': data['date'],
                'payment_type': data['payment_type'],
                'journal_id': code_journal.id,
                'payment_method_line_id': code_journal.outbound_payment_method_line_ids[:1].id
            }
            
            payment = request.env['account.payment'].sudo().create(payment_vals)
            payment.action_post()
            
            # NOUVEAU CODE : Associer le paiement à la facture
            # Méthode 1 : Utiliser reconcile_with_move si la facture n'est pas entièrement payée
            try:
                if reference_facture.payment_state in ['not_paid', 'partial']:
                    # Réconcilier le paiement avec la facture
                    payment_move = payment.move_id
                    facture_receivable_line = reference_facture.line_ids.filtered(
                        lambda line: line.account_id.account_type == 'asset_receivable'
                    )
                    payment_receivable_line = payment_move.line_ids.filtered(
                        lambda line: line.account_id.account_type == 'asset_receivable'
                    )
                    
                    if facture_receivable_line and payment_receivable_line:
                        # Réconcilier les lignes
                        lines_to_reconcile = facture_receivable_line + payment_receivable_line
                        lines_to_reconcile.reconcile()
                        
                # Méthode 2 : Ajouter une référence directe dans la facture (optionnel)
                # Vous pouvez créer un champ personnalisé dans account.move pour stocker la référence du paiement
                if hasattr(reference_facture, 'related_payment_ids'):
                    reference_facture.write({
                        'related_payment_ids': [(4, payment.id)]  # Many2many field
                    })
                
            except Exception as reconcile_error:
                _logger.warning(f"Erreur lors de la réconciliation: {str(reconcile_error)}")
            
            return http.Response(
                json.dumps({
                    'message': 'Paiement enregistré et lié à la facture',
                    'paiement': {
                        'id': payment.id,
                        'ref': payment.ref,
                        'reference_paiement': payment.reference_paiement,
                        'date': payment.date.strftime('%Y-%m-%d') if payment.date else None,
                        'amount': payment.amount,
                        'payment_type': payment.payment_type,
                        'partner_type': payment.partner_type,
                        'partner_id': payment.partner_id.id,
                        'partner_name': payment.partner_id.name,
                        'journal_id': payment.journal_id.id,
                        'journal_code': payment.journal_id.code,
                        'company_id': payment.company_id.id,
                        'state': payment.state,
                        'reconciled_invoice_id': reference_facture.id,
                        'reconciled_invoice_name': reference_facture.name,
                        'reconciled_invoices_count': payment.reconciled_invoices_count,
                    }
                }),
                content_type='application/json',
                status=200
            )
            
        except Exception as e:
            _logger.error(f"Erreur create_payment: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )
    @http.route('/api/paiements/<string:reference_paiement>', type='http', auth='none', methods=['GET'], csrf=False)
    @require_session
    def get_payment(self, reference_paiement, **kwargs):
        """Détail d'un paiement par référence"""
        try:
            _logger.info(f"reference_paiement: {reference_paiement}")
            payment = request.env['account.payment'].sudo().search([
                ('reference_paiement', '=', reference_paiement)
            ])
            
            if not payment:
                return http.Response(
                    json.dumps({'error': 'Paiement non trouvé'}),
                    content_type='application/json',
                    status=404
                )
            
            result = {
                'id': payment.id,
                'ref': payment.ref,
                'reference_paiement': payment.reference_paiement if payment.reference_paiement else "",
                'reference_facture': payment.reference_facture if payment.reference_facture else "",
                'amount': payment.amount,
                'date': payment.date.isoformat(),
                'partner_name': payment.partner_id.name,
                'state': payment.state,
                'reference_interne': payment.name if payment.name else ""
            }
            
            return http.Response(
            json.dumps({
                'message': 'Paiement enregistré',
                'paiement': {
                    'id': payment.id,
                    'ref': payment.ref,
                    'reference_paiement': payment.reference_paiement,
                    'reference_facture': payment.reference_facture,
                    'date': payment.date.strftime('%Y-%m-%d') if payment.date else None,
                    'amount': payment.amount,
                    'payment_type': payment.payment_type,
                    'partner_type': payment.partner_type,
                    'partner_id': payment.partner_id.id,
                    'partner_name': payment.partner_id.name,
                    'journal_id': payment.journal_id.id,
                    'journal_code': payment.journal_id.code,
                    'company_id': payment.company_id.id,
                    'state': payment.state,
                }
            }),
            content_type='application/json',
            status=200
        )

            
        except Exception as e:
            _logger.error(f"Erreur get_payment: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )
            
    @http.route('/api/produits', type='http', auth='none', methods=['GET'], csrf=False)
    @require_session
    def get_products(self, **kwargs):
        """Récupération des produits avec pagination et filtres"""
        try:
            # Récupération des paramètres de requête
            limit = int(request.params.get('limit', 100))  # Limite par défaut : 100
            offset = int(request.params.get('offset', 0))   # Décalage par défaut : 0
            search = request.params.get('search', '')       # Recherche textuelle
            active_only = request.params.get('active', 'true').lower() == 'true'
            
            # Construction du domaine de recherche
            domain = []
            
            # Filtre sur les produits actifs
            if active_only:
                domain.append(('active', '=', True))
            
            # Filtre de recherche textuelle
            if search:
                domain.append('|')
                domain.append(('name', 'ilike', search))
                domain.append(('default_code', 'ilike', search))
            
            # Récupération des produits
            products = request.env['product.product'].sudo().search(
                domain, 
                limit=limit, 
                offset=offset,
                order='name asc'
            )
            
            # Comptage total pour la pagination
            total_count = request.env['product.product'].sudo().search_count(domain)
            
            # Formatage des données
            products_data = []
            for product in products:
                product_data = {
                    'id': product.id,
                    'name': product.name,
                    'default_code': product.default_code,
                    'list_price': product.list_price,
                    'standard_price': product.standard_price,
                    'uom_name': product.uom_id.name if product.uom_id else '',
                    'categ_name': product.categ_id.name if product.categ_id else '',
                    'active': product.active,
                    'sale_ok': product.sale_ok,
                    'purchase_ok': product.purchase_ok,
                    'type': product.type,
                }
                products_data.append(product_data)
            
            # Réponse avec métadonnées de pagination
            response_data = {
                'products': products_data,
                'pagination': {
                    'total_count': total_count,
                    'limit': limit,
                    'offset': offset,
                    'has_next': (offset + limit) < total_count,
                    'has_previous': offset > 0
                }
            }
            
            return http.Response(
                json.dumps(response_data, default=str),
                content_type='application/json',
                status=200
            )
            
        except Exception as e:
            _logger.error(f"Erreur get_products: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur lors de la récupération des produits'}),
                content_type='application/json',
                status=500
            )
    @http.route('/produits/<string:default_code>', type='http', auth='none', methods=['GET'], csrf=False)
    @require_session
    def get_product_detail(self, default_code, **kwargs):
        """Récupération du détail d'un produit spécifique"""
        try:
            product = request.env['product.product'].sudo().search([('default_code', '=', default_code)], limit=1)
            
            if not product.exists():
                return http.Response(
                    json.dumps({'error': 'Produit non trouvé'}),
                    content_type='application/json',
                    status=404
                )
            
            # Données détaillées du produit
            product_data = {
                'id': product.id,
                'name': product.name,
                'default_code': product.default_code,
                'description': product.description,
                'description_sale': product.description_sale,
                'description_purchase': product.description_purchase,
                'list_price': product.list_price,
                'standard_price': product.standard_price,
                'uom_id': product.uom_id.id if product.uom_id else None,
                'uom_name': product.uom_id.name if product.uom_id else '',
                'categ_id': product.categ_id.id if product.categ_id else None,
                'categ_name': product.categ_id.name if product.categ_id else '',
                'active': product.active,
                'sale_ok': product.sale_ok,
                'purchase_ok': product.purchase_ok,
                'type': product.type,
                'weight': product.weight,
                'volume': product.volume,
                'barcode': product.barcode,
                'taxes_id': [tax.name for tax in product.taxes_id],
                'company_id': product.company_id.name if product.company_id else ""
            }
            
            return http.Response(
                json.dumps(product_data, default=str),
                content_type='application/json',
                status=200
            )
            
        except Exception as e:
            _logger.error(f"Erreur get_product_detail: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur lors de la récupération du produit'}),
                content_type='application/json',
                status=500
            )
    
    @http.route('/api/journaux/banques', type='http', auth='none', methods=['GET'], csrf=False)
    @require_session
    def get_banks(self, **kwargs):
        try:
            # Récupération des journaux
            banks = request.env['account.journal'].sudo().search([])
            
            banks_data = []
            for bank in banks:
                bank_data = {
                    'id': bank.id,
                    'name': bank.name,
                    'code': bank.code,
                    'type': bank.type,
                    'active': bank.active,
                    'currency_id': bank.currency_id.id if bank.currency_id else None,
                    'currency_name': bank.currency_id.name if bank.currency_id else '',
                    'company_id': bank.company_id.id if bank.company_id else None,
                    'company_name': bank.company_id.name if bank.company_id else '',
                    'bank_account_id': bank.bank_account_id.id if bank.bank_account_id else None,
                    'bank_id': bank.bank_id.id if bank.bank_id else None,
                    'bank_name': bank.bank_id.name if bank.bank_id else '',
                    'sequence': bank.sequence,
                }
                banks_data.append(bank_data)
            
            return http.Response(
                json.dumps({
                    'banks': banks_data,
                    'total': len(banks_data)
                }, default=str),
                content_type='application/json',
                status=200
            )
            
        except Exception as e:
            _logger.error(f"Erreur get_banks: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur lors de la récupération des banques'}),
                content_type='application/json',
                status=500
            )
            
    @http.route('/api/partner/titres', type='http', auth='public', methods=['GET'], csrf=False)
    @require_session
    def get_partner_titles(self, **kwargs):
        """Récupération de la liste des titres de partenaires"""
        try:
            # Récupération de tous les titres
            titles = request.env['res.partner.title'].sudo().search([])
            
            titles_data = []
            for title in titles:
                title_data = {
                    'id': title.id,
                    'name': title.name,
                    'shortcut': title.shortcut,
                }
                titles_data.append(title_data)
            
            return http.Response(
                json.dumps({
                    'titles': titles_data,
                    'total': len(titles_data)
                }, default=str),
                content_type='application/json',
                status=200
            )
            
        except Exception as e:
            _logger.error(f"Erreur get_partner_titles: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur lors de la récupération des titres'}),
                content_type='application/json',
                status=500
            )
            
    @http.route('/api/legal-status', type='http', auth='none', methods=['GET'], csrf=False)
    @require_session
    def get_legal_status(self, **kwargs):
        """Liste des statuts légaux"""
        try:
            session_id = request.httprequest.headers.get('session_id')
            
            if not session_id:
                return http.Response(
                    json.dumps({'error': 'Session ID requis'}),
                    content_type='application/json',
                    status=400
                )
        
            expiration = session_manager.refresh_session(session_id)
            
            if not expiration:
                return http.Response(
                    json.dumps({'error': 'Session invalide'}),
                    content_type='application/json',
                    status=401
                )
            
            legal_statuses = request.env['legal.status'].sudo().search([
                ('active', '=', True)
            ])
            
            result = []
            for status in legal_statuses:
                result.append({
                    'id': status.id,
                    'name': status.name,
                    'description': status.description,
                    'active': status.active,
                    'code' : status.code if status.code else None,
                })
            
            return http.Response(
                json.dumps(result),
                content_type='application/json',
                status=200
            )
        except Exception as e:
            _logger.error(f"Erreur get_legal_status: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )

    @http.route('/api/segmentations', type='http', auth='none', methods=['GET'], csrf=False)
    @require_session
    def get_segmentations(self, **kwargs):
        """Liste des segmentations"""
        try:
            session_id = request.httprequest.headers.get('session_id')
            
            if not session_id:
                return http.Response(
                    json.dumps({'error': 'Session ID requis'}),
                    content_type='application/json',
                    status=400
                )
        
            expiration = session_manager.refresh_session(session_id)
            
            if not expiration:
                return http.Response(
                    json.dumps({'error': 'Session invalide'}),
                    content_type='application/json',
                    status=401
                )
            
            segmentations = request.env['res.segmentation'].sudo().search([
                ('active', '=', True)
            ])
            
            result = []
            for segmentation in segmentations:
                result.append({
                    'id': segmentation.id,
                    'name': segmentation.name,
                    'description': segmentation.description,
                    'active': segmentation.active , 
                    'code' : segmentation.code if segmentation.code else None,
                })
            
            return http.Response(
                json.dumps(result),
                content_type='application/json',
                status=200
            )
        except Exception as e:
            _logger.error(f"Erreur get_segmentations: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )

    @http.route('/api/regime-imposition', type='http', auth='none', methods=['GET'], csrf=False)
    @require_session
    def get_regime_imposition(self, **kwargs):
        """Liste des régimes d'imposition"""
        try:
            session_id = request.httprequest.headers.get('session_id')
            
            if not session_id:
                return http.Response(
                    json.dumps({'error': 'Session ID requis'}),
                    content_type='application/json',
                    status=400
                )
        
            expiration = session_manager.refresh_session(session_id)
            
            if not expiration:
                return http.Response(
                    json.dumps({'error': 'Session invalide'}),
                    content_type='application/json',
                    status=401
                )
            
            regimes = request.env['res.regime.imposition'].sudo().search([
                ('active', '=', True)
            ])
            
            result = []
            for regime in regimes:
                result.append({
                    'id': regime.id,
                    'name': regime.name,
                    'description': regime.description,
                    'active': regime.active,
                    'code': regime.code if regime.code else None,
                })
            
            return http.Response(
                json.dumps(result),
                content_type='application/json',
                status=200
            )
        except Exception as e:
            _logger.error(f"Erreur get_regime_imposition: {str(e)}")
            return http.Response(
                json.dumps({'error': 'Erreur interne'}),
                content_type='application/json',
                status=500
            )


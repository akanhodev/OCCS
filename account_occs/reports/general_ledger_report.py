from odoo import models, api
from odoo.tools import get_lang


class GeneralLedgerReportHandlerSimple(models.AbstractModel):
    _inherit = 'account.general.ledger.report.handler'

    # @api.model
    # def _get_custom_display_config(self):
    #     """Retourne la configuration d'affichage personnalisée"""
    #     return {
    #         'nature_name': {'name': 'Nature', 'class': 'text-center'},
    #         'domaine_name': {'name': 'Domaine', 'class': 'text-center'},
    #         'project_name': {'name': 'Projet', 'class': 'text-center'},
    #     }

    # def _get_query_amls(self, options, expanded_account=None, offset=0, limit=None, load_one_more=False):
    #     """Ajouter les champs personnalisés à la requête"""
    #     query, params = super()._get_query_amls(options, expanded_account, offset, limit, load_one_more)
    #
    #     # Rechercher la position pour insérer nos champs
    #     select_pos = query.find("SELECT")
    #     from_pos = query.find("FROM")
    #
    #     if select_pos != -1 and from_pos != -1:
    #         # Extraire la partie SELECT
    #         select_part = query[select_pos:from_pos]
    #
    #         # Ajouter nos champs personnalisés
    #         custom_fields = """
    #             , nature_depense.name                            AS nature_name,
    #             , domaine_business.name                            AS domaine_name,
    #             , project_project.name                            AS project_name,
    #         """
    #
    #         # Reconstruire la requête
    #         new_select = select_part + custom_fields
    #         rest_of_query = query[from_pos:]
    #
    #         # Ajouter les jointures
    #         joins = """
    #             LEFT JOIN nature_depense nature_depense         ON nature_depense.id = account_move_line.nature_id
    #             LEFT JOIN domaine_business domaine_business     ON domaine_business.id = account_move_line.domaine_id
    #             LEFT JOIN project_project project_project    ON project_project.id = account_move_line.project_id
    #         """
    #
    #         # Trouver où insérer les jointures (après les jointures existantes)
    #         where_pos = rest_of_query.find("WHERE")
    #         if where_pos != -1:
    #             query = new_select + rest_of_query[:where_pos] + joins + " " + rest_of_query[where_pos:]
    #         else:
    #             query = new_select + rest_of_query + joins
    #
    #     return query, params

    def _get_query_amls(self, report, options, expanded_account_ids, offset=0, limit=None):
        """ Construct a query retrieving the account.move.lines when expanding a report line with or without the load
        more.
        :param options:               The report options.
        :param expanded_account_ids:  The account.account ids corresponding to consider. If None, match every account.
        :param offset:                The offset of the query (used by the load more).
        :param limit:                 The limit of the query (used by the load more).
        :return:                      (query, params)
        """
        additional_domain = [('account_id', 'in', expanded_account_ids)] if expanded_account_ids is not None else None
        queries = []
        all_params = []
        lang = self.env.user.lang or get_lang(self.env).code
        journal_name = f"COALESCE(journal.name->>'{lang}', journal.name->>'en_US')" if \
            self.pool['account.journal'].name.translate else 'journal.name'
        account_name = f"COALESCE(account.name->>'{lang}', account.name->>'en_US')" if \
            self.pool['account.account'].name.translate else 'account.name'
        for column_group_key, group_options in report._split_options_per_column_group(options).items():
            # Get sums for the account move lines.
            # period: [('date' <= options['date_to']), ('date', '>=', options['date_from'])]
            tables, where_clause, where_params = report._query_get(group_options, domain=additional_domain, date_scope='strict_range')
            ct_query = report._get_query_currency_table(group_options)
            query = f'''
                (SELECT
                    account_move_line.id,
                    account_move_line.date,
                    account_move_line.date_maturity,
                    account_move_line.name,
                    account_move_line.ref,
                    account_move_line.company_id,
                    account_move_line.account_id,
                    account_move_line.payment_id,
                    account_move_line.partner_id,
                    account_move_line.currency_id,
                    account_move_line.amount_currency,
                    COALESCE(account_move_line.invoice_date, account_move_line.date)                 AS invoice_date,
                    ROUND(account_move_line.debit * currency_table.rate, currency_table.precision)   AS debit,
                    ROUND(account_move_line.credit * currency_table.rate, currency_table.precision)  AS credit,
                    ROUND(account_move_line.balance * currency_table.rate, currency_table.precision) AS balance,
                    move.name                               AS move_name,
                    company.currency_id                     AS company_currency_id,
                    partner.name                            AS partner_name,
                    nature_depense.name                     AS nature_name,
                    domaine_business.name                   AS domaine_name,
                    project_project.reference                    AS project_name,
                    move.move_type                          AS move_type,
                    account.code                            AS account_code,
                    {account_name}                          AS account_name,
                    journal.code                            AS journal_code,
                    {journal_name}                          AS journal_name,
                    full_rec.id                             AS full_rec_name,
                    %s                                      AS column_group_key
                FROM {tables}
                JOIN account_move move                      ON move.id = account_move_line.move_id
                LEFT JOIN {ct_query}                        ON currency_table.company_id = account_move_line.company_id
                LEFT JOIN res_company company               ON company.id = account_move_line.company_id
                LEFT JOIN res_partner partner               ON partner.id = account_move_line.partner_id
                LEFT JOIN account_account account           ON account.id = account_move_line.account_id
                LEFT JOIN account_journal journal           ON journal.id = account_move_line.journal_id
                LEFT JOIN account_full_reconcile full_rec   ON full_rec.id = account_move_line.full_reconcile_id
                LEFT JOIN nature_depense nature_depense         ON nature_depense.id = account_move_line.nature_id
                LEFT JOIN domaine_business domaine_business     ON domaine_business.id = account_move_line.domaine_id
                LEFT JOIN project_project project_project    ON project_project.id = account_move_line.project_id
                WHERE {where_clause}
                ORDER BY account_move_line.date, account_move_line.id)
            '''

            queries.append(query)
            all_params.append(column_group_key)
            all_params += where_params

        full_query = " UNION ALL ".join(queries)

        if offset:
            full_query += ' OFFSET %s '
            all_params.append(offset)
        if limit:
            full_query += ' LIMIT %s '
            all_params.append(limit)

        return (full_query, all_params)
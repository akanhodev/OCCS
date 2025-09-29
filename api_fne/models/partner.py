# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

import base64
import collections
import datetime
import hashlib
import pytz
import threading
import time
import math
import re

import requests
from lxml import etree
from werkzeug import urls

from odoo import api, fields, models, tools, SUPERUSER_ID, _
from odoo.modules import get_module_resource
from odoo.osv.expression import get_unaccent_wrapper
from odoo.exceptions import UserError, ValidationError
from odoo.tools import pycompat
from datetime import datetime
from datetime import date
import calendar

from dateutil.relativedelta import relativedelta


class ResPartner(models.Model):
    _inherit = "res.partner"

    type_client = fields.Selection([
        ('B2B', 'B2B (Entreprise)'),
        ('B2C', 'B2C (Consommateur final)'),
        ('B2G', 'B2G Etat et Collectivités)'),
        ('B2F', 'B2F (Client international)'),
    ], string='Type client', default='B2B', track_visibility="always")
    ncc = fields.Char(string="NCC",related='vat', track_visibility="always")


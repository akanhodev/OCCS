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


class ResCompany(models.Model):
    _inherit = "res.company"


    url = fields.Char(string="Url", track_visibility="always", default="54.247.95.108")
    api_key = fields.Char(string="Api key", track_visibility="always")
    pos = fields.Char(string="Point of sale", track_visibility="always")
    number_holidays_locaux = fields.Float('Employés locaux',readonly=False)
    number_holidays_expat = fields.Float('Employés expatrié',readonly=False)
    entity = fields.Char("Établissement")


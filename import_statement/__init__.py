# -*- coding:utf-8 -*-

from . import wizard , models

import subprocess

def pre_init_hook(cr):
    try:
        subprocess.check_call(['pip3', 'install', 'openpyxl'])
        print("✅ openpyxl installé avec succès")
    except subprocess.CalledProcessError as e:
        print("❌ Échec de l'installation de openpyxl :", e)
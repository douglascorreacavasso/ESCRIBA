# -*- coding: utf-8 -*-
"""Caminhos e gravação segura (mesmo jeito do _NUCLEO_ROBOS: .tmp -> .bak -> troca)."""
import json
import os
import unicodedata

PROGRAMA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAIZ = os.path.dirname(PROGRAMA)                       # E:\PROJETOS\Escriba
ENTRADA = os.path.join(RAIZ, 'ENTRADA')
DADOS = os.environ.get('ESCRIBA_DADOS', os.path.join(PROGRAMA, 'DADOS'))
SAIDA = os.path.join(PROGRAMA, 'SAIDA')
LINGUAS = os.path.join(PROGRAMA, 'DADOS_FIXOS', 'linguas')
GEP_DIR = os.environ.get('ESCRIBA_GEP_DIR', r'E:\PROJETOS\_COMUM\NERAEL_GEP')


def pasta_pagina(nome):
    p = os.path.join(DADOS, 'paginas', nome)
    os.makedirs(p, exist_ok=True)
    return p


def gravar_json(caminho, obj):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    tmp = caminho + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    if os.path.exists(caminho):
        try:
            os.replace(caminho, caminho + '.bak')
        except OSError:
            pass
    os.replace(tmp, caminho)


def ler_json(caminho, padrao=None):
    for c in (caminho, caminho + '.bak'):
        try:
            with open(c, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            continue
    return padrao


def sem_acento(s):
    s = unicodedata.normalize('NFKD', str(s))
    return ''.join(c for c in s if not unicodedata.combining(c)).lower()


def nome_seguro(s):
    s = sem_acento(s)
    return ''.join(c if c.isalnum() or c in '_-' else '_' for c in s)[:80] or 'pagina'

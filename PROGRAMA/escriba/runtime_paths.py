"""Caminhos estáveis para o aplicativo instalado, sem apagar dados anteriores."""
import os, sys
from pathlib import Path

def raiz_usuario():
    return Path(os.environ.get('LOCALAPPDATA', str(Path.home()/'.local'/'share')))/'ESCRIBA'

def clones():
    home=Path.home()
    yield home/'Documents'/'GitHub'/'ESCRIBA'
    for v in ('OneDrive','OneDriveCommercial','OneDriveConsumer'):
        if os.environ.get(v):yield Path(os.environ[v])/'Documents'/'GitHub'/'ESCRIBA'

def dados():
    if os.environ.get('ESCRIBA_DADOS'):return Path(os.environ['ESCRIBA_DADOS']).expanduser().resolve()
    if not getattr(sys,'frozen',False):return Path(__file__).resolve().parents[1]/'DADOS'
    local=raiz_usuario()/'DADOS'
    if local.exists():return local
    for clone in clones():
        antigo=clone/'PROGRAMA'/'DADOS'
        if antigo.is_dir():return antigo
    return local

def acervos():
    if os.environ.get('ESCRIBA_ACERVO'):yield Path(os.environ['ESCRIBA_ACERVO']).expanduser()
    yield raiz_usuario()/'ACERVO'
    for p in Path(__file__).resolve().parents:yield p/'TREINAMENTO'/'ACERVO'
    for p in Path(sys.executable).resolve().parents:yield p/'TREINAMENTO'/'ACERVO'
    for clone in clones():yield clone/'TREINAMENTO'/'ACERVO'
    yield raiz_usuario()/'ACERVO_OFICIAL'

def icone():
    for p in (Path(__file__).resolve().parents[1]/'empacotamento'/'escriba.ico',Path(__file__).resolve().parents[1]/'escriba.ico'):
        if p.is_file():return p
    return None

def logs():
    p=raiz_usuario()/'logs';p.mkdir(parents=True,exist_ok=True);return p

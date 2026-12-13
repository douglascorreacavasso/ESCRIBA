"""Caminhos estáveis para o aplicativo instalado, sem apagar dados anteriores."""
import os, sys, json, tempfile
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

def preferencias():
    p=raiz_usuario()/'CONFIGURACAO'/'preferencias.json'
    try:
        d=json.loads(p.read_text(encoding='utf8'))
        return d if isinstance(d,dict) else {}
    except (OSError,ValueError):return {}

def guardar_preferencias(**valores):
    p=raiz_usuario()/'CONFIGURACAO'/'preferencias.json'
    p.parent.mkdir(parents=True,exist_ok=True)
    d=preferencias();d.update(valores)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=p.parent,delete=False) as f:
        tmp=Path(f.name);json.dump(d,f,ensure_ascii=False,indent=2)
    try:os.replace(tmp,p)
    finally:tmp.unlink(missing_ok=True)
    return d

def acervo_pesquisado():
    # Override explícito do processo deve prevalecer sobre preferências antigas.
    override=os.environ.get('ESCRIBA_ACERVO')
    if override:
        b=Path(override).expanduser()
        if b.is_dir():return b
    p=preferencias().get('acervo')
    bases=([Path(p)] if isinstance(p,str) and p else [])+list(acervos())
    for b in bases:
        if (b/'_ESCRIBA_RETROATIVO'/'RELATORIO.json').is_file():return b
    for b in bases:
        if (b/'PROCESSAR').is_dir():return b
    return None

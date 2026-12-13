"""Evidência local por sessão. Captura exclusivamente uma janela própria."""
import ctypes,hashlib,json,os,sys,time,uuid,zipfile
from datetime import datetime,timezone
from pathlib import Path
from PIL import ImageGrab
from .retroativo import gravar

ARQUIVO='EVIDENCIAS_EXECUCAO.zip'
INDICE='EVIDENCIAS_EXECUCAO.json'

def agora():
    return datetime.now(timezone.utc).isoformat()

def janela(w):
    # Não usar bbox, captura de monitor ou fallback para a área de trabalho.
    if sys.platform!='win32':raise RuntimeError('Captura de janela disponível apenas no Windows')
    if not w.winfo_viewable() or w.state()!='normal' and w.state()!='zoomed':
        raise RuntimeError('Janela não visível ou minimizada')
    from ctypes import wintypes
    u=ctypes.WinDLL('user32',use_last_error=True)
    u.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT];u.GetAncestor.restype=wintypes.HWND
    u.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    u.GetWindowThreadProcessId.restype=wintypes.DWORD
    hwnd=u.GetAncestor(w.winfo_id(),2)
    pid=wintypes.DWORD()
    if not hwnd or not u.GetWindowThreadProcessId(hwnd,ctypes.byref(pid)) or pid.value!=os.getpid():
        raise RuntimeError('Identidade da janela não verificada')
    im=ImageGrab.grab(window=hwnd).convert('RGB')
    if min(im.size)<50 or max(im.size)>10000 or im.width*im.height>25000000:
        raise RuntimeError('Dimensão da captura inválida')
    if all(lo==hi for lo,hi in im.getextrema()):
        raise RuntimeError('Captura vazia ou uniforme')
    im.thumbnail((1600,1200))
    return im

class Sessao:
    """Uma sessão mantém diário e prints reais; nenhuma captura é inventada."""
    def __init__(self,out,modo,prints=True,intervalo=300,maximo=120):
        self.out=Path(out);self.out.mkdir(parents=True,exist_ok=True)
        self.id=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')+'_'+uuid.uuid4().hex[:10]
        self.pasta=self.out/'sessoes_evidencias'/self.id;self.pasta.mkdir(parents=True)
        self.inicio=agora();self.relogio=time.monotonic();self.ultima=None;self.fase=None
        self.prints=bool(prints);self.intervalo=max(1,int(intervalo));self.maximo=max(2,int(maximo))
        self.capturas=[];self.falhas=0;self.tentativas=0;self.eventos=0;self.fechada=False
        self.modo=modo
        self.evento('inicio',modo)
    def evento(self,tipo,texto):
        if self.fechada:return
        row=dict(utc=agora(),segundos=round(time.monotonic()-self.relogio,3),tipo=tipo,texto=str(texto)[:4000])
        with (self.pasta/'eventos.jsonl').open('a',encoding='utf8') as f:
            f.write(json.dumps(row,ensure_ascii=False)+'\n')
        self.eventos+=1
    def captura(self,obter,motivo,forcar=False,final=False):
        if self.fechada or not self.prints:return
        limite=self.maximo if final else self.maximo-1
        if self.tentativas>=limite:return
        t=time.monotonic()
        if not forcar and self.ultima is not None and t-self.ultima<self.intervalo:return
        self.ultima=t;self.tentativas+=1
        try:
            im=obter()
            name=f'janela-{self.tentativas:03d}.png';p=self.pasta/name
            tmp=p.with_suffix('.tmp')
            try:im.save(tmp,format='PNG');tmp.replace(p)
            finally:tmp.unlink(missing_ok=True)
            self.capturas.append(dict(arquivo=name,utc=agora(),motivo=str(motivo)[:200],
                largura=im.width,altura=im.height,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
            self.evento('captura',name)
        except Exception as e:
            self.falhas+=1;self.evento('captura_indisponivel',str(e))
    def concluir(self,estado,resumo=None):
        if self.fechada:return
        self.evento('fim',estado)
        d=dict(versao=1,sessao=self.id,inicio_utc=self.inicio,fim_utc=agora(),
            duracao_segundos=round(time.monotonic()-self.relogio,3),modo=self.modo,estado=estado,
            eventos=self.eventos,capturas=self.capturas,falhas_captura=self.falhas,
            tentativas_captura=self.tentativas,prints_ativados=self.prints,resumo=resumo or {},
            aviso='Capturas da janela ESCRIBA, não do monitor. Podem conter caminhos locais. Revise antes de publicar; nenhum envio automático.')
        gravar(self.pasta/'INDICE.json',d)
        tmp=self.out/(ARQUIVO+'.tmp')
        try:
            with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
                for name in ['INDICE.json','eventos.jsonl']+[x['arquivo'] for x in self.capturas]:
                    z.write(self.pasta/name,name)
            tmp.replace(self.out/ARQUIVO)
            gravar(self.out/INDICE,d)
            self.fechada=True
            return d
        finally:tmp.unlink(missing_ok=True)

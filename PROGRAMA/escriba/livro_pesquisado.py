"""Visualização do acervo investigado, sem duplicar imagens ou confirmar faces."""
import json,hashlib,zipfile,io
from collections import defaultdict
from .retroativo import gravar
from .lexico_evidencial import chave
from pathlib import Path, PureWindowsPath
from PIL import Image, ImageDraw, ImageOps
from .runtime_paths import acervo_pesquisado
from .retroativo import SAIDA

class LivroPesquisado:
    def __init__(self,base=None):
        self.base=Path(base or acervo_pesquisado())
        out=self.base/SAIDA
        r=json.loads((out/'RECONCILIACAO_FACES.json').read_text(encoding='utf8'))
        def ordem(g):
            rot=g.get('rotulos_candidatos',[])
            nums=[int(x) for x in rot if str(x).isdigit()]
            return (not bool(nums),min(nums,default=10**9),g['id'])
        self.faces=sorted(r['grupos'],key=ordem)
        self.total_grupos=len(self.faces)
        self.pendentes=r.get('detalhes_sem_referencia',[])
        self.faces += [dict(id='DET_'+x['sha256'][:16],referencia=x,vistas=[x],detalhes=[],rotulos_candidatos=[],detalhe_pendente=True) for x in self.pendentes]
        self.linhas={}
        p=out/'CORPUS_PROVISORIO.json'
        if p.is_file():
            for l in json.loads(p.read_text(encoding='utf8'))['linhas']:
                self.linhas.setdefault(l['face_candidata'],[]).append(l)
        self.variantes=defaultdict(list)
        p=out/'TEXTOS_PRIORITARIOS.json'
        if p.is_file():
            vr=json.loads(p.read_text(encoding='utf8')).get('variantes_caligraficas',{})
            for v in vr.get('propostas',[]):self.variantes[v['captura']].append(v)
        self.indices={g['id']:i for i,g in enumerate(self.faces)}
        self.ocorrencias=defaultdict(list)
        for g,ls in self.linhas.items():
            if g not in self.indices:continue
            for l in ls:
                for j,(t,b) in enumerate(zip(l['tokens'],l['caixas'])):
                    if t and b:self.ocorrencias[t].append((self.indices[g],l,j))
        self.esperadas=r.get('faces_fisicas_esperadas',200)
        self.confirmadas=r.get('faces_confirmadas',0)
    def nome(self,i):
        g=self.faces[i];r=', '.join(g.get('rotulos_candidatos',[]))
        if g.get('detalhe_pendente'):return 'Detalhe sem referência • '+g['id']
        return (f'[{r}?] ' if r else '')+g['id']+' • '+str(len(self.vistas(i)))+' foto(s)'
    def vistas(self,i):
        g=self.faces[i];rows=[g['referencia']];vistos={g['referencia']['sha256']}
        for r in g.get('vistas',[])+g.get('detalhes',[]):
            if r['sha256'] not in vistos:rows.append(r);vistos.add(r['sha256'])
        return rows
    def imagem(self,i,marcar=True,tamanho=(900,1250),vista=0):
        g=self.faces[i];ref=self.vistas(i)[vista];rel=PureWindowsPath(ref['arquivo'])
        if rel.is_absolute() or rel.drive or '..' in rel.parts:raise ValueError('Caminho da imagem inválido')
        p=(self.base.joinpath(*rel.parts)).resolve()
        if not p.is_relative_to(self.base.resolve()):raise ValueError('Imagem fora do acervo')
        with Image.open(p) as src:
            im=ImageOps.exif_transpose(src).convert('RGB');im.thumbnail(tamanho)
        if marcar and vista==0:
            d=ImageDraw.Draw(im);w,h=im.size
            for l in self.linhas.get(g['id'],[]):
                def xy(b):return tuple(round(v*(w if k%2==0 else h)) for k,v in enumerate(b))
                d.rectangle(xy(l['faixa']),outline='#eab65a',width=2)
                for t,b in zip(l['tokens'],l['caixas']):
                    if b is None:continue
                    d.rectangle(xy(b),outline='#35c9b1' if t else '#ef7564',width=2)
            # Roxo: hipótese de variante ainda não incorporada ao grupo.
            ident='1:'+ref['sha256']+':imagem'
            for v in self.variantes.get(ident,[]):
                b=tuple(round(a*(w if k%2==0 else h)) for k,a in enumerate(v['caixa']))
                d.rectangle(b,outline='#9d55c2',width=3)
        return im
    def entrada_digital(self,i,z):
        g=self.faces[i];idx=json.loads(z.read('INDICE.json'))
        p=next((x for x in idx['paginas'] if x['face_candidata']==g['id'] and x['sha256_fonte']==g['referencia']['sha256']),None)
        if not p:raise ValueError('Esta face ainda não possui desenho digital. Continue a análise.')
        return p
    def dados_digitais(self,i):
        with zipfile.ZipFile(self.base/SAIDA/'LIVRO_DIGITAL.zip') as z:
            return json.loads(z.read(self.entrada_digital(i,z)['dados']))
    def imagem_digital(self,i,tamanho=(900,1250)):
        out=self.base/SAIDA
        with zipfile.ZipFile(out/'LIVRO_DIGITAL.zip') as z:
            p=self.entrada_digital(i,z)
            with Image.open(io.BytesIO(z.read(p['png']))) as src:
                im=src.convert('RGB');im.thumbnail(tamanho);return im
    def texto(self,i):
        g=self.faces[i];ls=self.linhas.get(g['id'],[])
        if g.get('detalhe_pendente'):return self.nome(i)+'\n'+str(g['referencia'].get('motivo','Associação ainda pendente'))
        linhas=[' '.join(t or '□' for t in l['tokens']) for l in ls]
        nv=len(self.variantes.get('1:'+g['referencia']['sha256']+':imagem',[]))
        return f'{self.nome(i)}\n{len(ls)} faixas provisórias • ordem e significado não confirmados.\n{nv} variantes gráficas propostas (caixas roxas; não incorporadas).\n\n'+'\n'.join(linhas)

    def localizar(self,i,x,y):
        """Escolhe a menor caixa que contém o ponto normalizado."""
        hit=[]
        for l in self.linhas.get(self.faces[i]['id'],[]):
            for j,(t,b) in enumerate(zip(l['tokens'],l['caixas'])):
                if t and b and b[0]<=x<=b[2] and b[1]<=y<=b[3]:
                    hit.append(((b[2]-b[0])*(b[3]-b[1]),l['id'],j,l))
        if not hit:return None
        _,_,j,l=min(hit,key=lambda z:z[:3])
        return l,j

    def selecao(self,i,l,j,n=1):
        """Aceita até oito unidades da mesma faixa, sem atravessar lacunas."""
        if not 1<=n<=8 or not 0<=j<len(l['tokens']):raise ValueError('Seleção inválida')
        g=self.faces[i]
        if l not in self.linhas.get(g['id'],[]):raise ValueError('Linha fora da referência')
        ts=l['tokens'][j:j+n];bs=l['caixas'][j:j+n]
        if len(ts)!=n or any(not t or not b for t,b in zip(ts,bs)):raise ValueError('A seleção atravessa uma lacuna ou o fim da linha.')
        sha=g['referencia']['sha256']
        if l['captura'].split(':')[1]!=sha:raise ValueError('Captura diferente da referência')
        for b in bs:chave(sha,b)
        return sha,ts,bs

    def registrar_pista(self,i,l,j,n,conceito,fonte):
        sha,ts,bs=self.selecao(i,l,j,n)
        conceito=conceito.strip();fonte=fonte.strip()
        if not conceito or len(conceito)>160 or not fonte or len(fonte)>1000:raise ValueError('Informe conceito e fonte válidos.')
        # Garante que a fotografia não mudou desde a investigação.
        ref=self.faces[i]['referencia'];rel=PureWindowsPath(ref['arquivo'])
        if rel.is_absolute() or rel.drive or '..' in rel.parts:raise ValueError('Caminho inválido')
        p=self.base.joinpath(*rel.parts).resolve()
        if not p.is_relative_to(self.base.resolve()):raise ValueError('Imagem fora do acervo')
        h=hashlib.sha256()
        with p.open('rb') as f:
            for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
        if h.hexdigest()!=sha:raise ValueError('Fotografia mudou. Reexecute a investigação antes de registrar pistas.')
        arq=self.base/'ANCORAS_SEMANTICAS.json'
        if arq.is_file() and arq.stat().st_size>2_000_000:raise ValueError('Arquivo de pistas excede limite')
        rows=json.loads(arq.read_text(encoding='utf8')) if arq.is_file() else []
        if not isinstance(rows,list):raise ValueError('Arquivo de pistas inválido; original preservado.')
        row=dict(sha256=sha,caixas=bs,conceito=conceito,fonte=fonte,revisado_usuario=True)
        if row in rows:return False
        if len(rows)>=500:raise ValueError('Limite de 500 pistas atingido.')
        rows.append(row);gravar(arq,rows);return True

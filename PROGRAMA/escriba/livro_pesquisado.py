"""Visualização do acervo investigado, sem duplicar imagens ou confirmar faces."""
import json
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
        return im
    def texto(self,i):
        g=self.faces[i];ls=self.linhas.get(g['id'],[])
        if g.get('detalhe_pendente'):return self.nome(i)+'\n'+str(g['referencia'].get('motivo','Associação ainda pendente'))
        linhas=[' '.join(t or '□' for t in l['tokens']) for l in ls]
        return f'{self.nome(i)}\n{len(ls)} faixas provisórias • ordem e significado não confirmados.\n\n'+'\n'.join(linhas)

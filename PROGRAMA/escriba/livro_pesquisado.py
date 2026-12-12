"""Visualização do acervo investigado, sem duplicar imagens ou confirmar faces."""
import json
from pathlib import Path
from PIL import Image, ImageDraw
from .runtime_paths import acervo_pesquisado
from .retroativo import SAIDA

class LivroPesquisado:
    def __init__(self,base=None):
        self.base=Path(base or acervo_pesquisado())
        out=self.base/SAIDA
        r=json.loads((out/'RECONCILIACAO_FACES.json').read_text(encoding='utf8'))
        self.faces=sorted(r['grupos'],key=lambda g:(not bool(g.get('rotulos_candidatos')),g.get('rotulos_candidatos',[]),g['id']))
        self.linhas={}
        p=out/'CORPUS_PROVISORIO.json'
        if p.is_file():
            for l in json.loads(p.read_text(encoding='utf8'))['linhas']:
                self.linhas.setdefault(l['face_candidata'],[]).append(l)
        self.esperadas=r.get('faces_fisicas_esperadas',200)
        self.confirmadas=r.get('faces_confirmadas',0)
    def nome(self,i):
        g=self.faces[i];r=', '.join(g.get('rotulos_candidatos',[]))
        return (f'[{r}?] ' if r else '')+g['id']+' • '+str(len(g.get('vistas',[])))+' vista(s)'
    def imagem(self,i,marcar=True,tamanho=(900,1250)):
        g=self.faces[i];ref=g['referencia'];p=(self.base/ref['arquivo']).resolve()
        if not p.is_relative_to(self.base.resolve()):raise ValueError('Imagem fora do acervo')
        with Image.open(p) as src:
            im=src.convert('RGB');im.thumbnail(tamanho)
        if marcar:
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
        linhas=[' '.join(t or '□' for t in l['tokens']) for l in ls]
        return f'{self.nome(i)}\n{len(ls)} faixas provisórias • ordem e significado não confirmados.\n\n'+'\n'.join(linhas)

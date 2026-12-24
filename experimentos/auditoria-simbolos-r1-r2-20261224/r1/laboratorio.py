import hashlib, json, os, shutil, time, uuid
from pathlib import Path
from collections import Counter
import cv2
import numpy as np
from .preparo import preparar
from .recorte import recortar_pagina, desenhar_caixas

def save(path, data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    os.replace(tmp,path)

class Laboratorio:
    def __init__(self, base):
        self.base=Path(base); self.base.mkdir(parents=True,exist_ok=True)
    def livros(self):
        return sorted(p.name for p in self.base.iterdir() if (p/'livro.json').is_file())
    def novo(self,nome):
        if not nome.strip(): raise ValueError('Informe o nome do livro.')
        ident=uuid.uuid4().hex
        pasta=self.base/ident; pasta.mkdir()
        save(pasta/'livro.json',{'nome':nome,'origem':'pessoal','direitos':'privado','grupos':{},'historico':[]})
        return ident
    def livro(self,ident):
        if ident not in self.livros(): raise ValueError('Livro inexistente')
        return json.loads((self.base/ident/'livro.json').read_text(encoding='utf8'))
    def paginas(self,ident):
        self.livro(ident)
        return sorted(p.name for p in (self.base/ident).glob('p_*') if p.is_dir() and not p.name.endswith('.tmp') and (p/'simbolos.json').is_file())
    def importar(self,ident,arquivo,rotacao=None,cantos=None):
        livro=self.livro(ident); raw=Path(arquivo).read_bytes()
        if len(raw)>40_000_000: raise ValueError('Arquivo acima de 40 MB')
        sha=hashlib.sha256(raw).hexdigest(); pasta=self.base/ident/('p_'+sha)
        if (pasta/'simbolos.json').exists(): return pasta.name
        img=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
        if img is None: raise ValueError('Imagem inválida')
        if img.shape[0]*img.shape[1]>25_000_000: raise ValueError('Reduza a imagem para até 25 megapixels')
        escala=min(1,1800/max(img.shape[:2]))
        if escala<1: img=cv2.resize(img,None,fx=escala,fy=escala,interpolation=cv2.INTER_AREA)
        staging=pasta.with_name(pasta.name+'.tmp')
        if staging.exists(): shutil.rmtree(staging)
        staging.mkdir()
        try:
            (staging/'original.bin').write_bytes(raw)
            prep=preparar(img,escala=1 if max(img.shape[:2])>1300 else 2,rotacao=rotacao,cantos=cantos)
            pag=recortar_pagina(prep,str(staging))
            for nome,im in prep['etapas'].items(): cv2.imwrite(str(staging/(nome+'.png')),im)
            desenhar_caixas(prep,pag,str(staging/'caixas.png'))
            for s in pag['simbolos']:
                crop=cv2.imread(str(staging/s['arquivo']),0)
                if crop is None: raise ValueError('Recorte ausente')
                s['descritor']=self.descritor(crop).tolist()
            save(staging/'simbolos.json',pag)
            save(staging/'meta.json',{'nome':Path(arquivo).name,'sha256':sha,'estado':'completa','escala_entrada':escala,'qualidade':prep.get('qualidade',{}),'M':prep['M']})
            staging.rename(pasta)
        except Exception:
            shutil.rmtree(staging,ignore_errors=True); raise
        return pasta.name
    @staticmethod
    def descritor(crop):
        mask=255-crop
        h,w=mask.shape; fator=28/max(h,w)
        r=cv2.resize(mask,(max(1,round(w*fator)),max(1,round(h*fator))))
        canvas=np.zeros((32,32),np.uint8); y=(32-r.shape[0])//2;x=(32-r.shape[1])//2
        canvas[y:y+r.shape[0],x:x+r.shape[1]]=r
        return (cv2.resize(canvas,(8,8),interpolation=cv2.INTER_AREA).astype(float)/255).round(4)
    def dados(self,ident,pagina):
        if pagina not in self.paginas(ident): raise ValueError('Página inexistente')
        return json.loads((self.base/ident/pagina/'simbolos.json').read_text(encoding='utf8'))
    def agrupar(self,ident):
        from .alfabeto_global import agrupar
        livro=self.livro(ident)
        grupos=agrupar(self,ident,livro)
        save(self.base/ident/'livro.json',livro)
        return grupos
    def corrigir(self,ident,grupo,leitura):
        l=self.livro(ident);g=l['grupos'][grupo]
        l['historico'].append({'tipo':'leitura','grupo':grupo,'anterior':g['leitura'],'nova':leitura,'hora':time.time()})
        g['leitura']=leitura;save(self.base/ident/'livro.json',l)
    def mover(self,ident,chave,destino):
        l=self.livro(ident); gs=l['grupos']
        origem=next(k for k,g in gs.items() if chave in g['membros'])
        if origem==destino:return
        if destino not in gs:raise ValueError('Grupo inexistente')
        gs[origem]['membros'].remove(chave);gs[destino]['membros'].append(chave)
        l['historico'].append({'tipo':'mover','chave':chave,'origem':origem,'destino':destino})
        save(self.base/ident/'livro.json',l)
    def desfazer(self,ident):
        l=self.livro(ident)
        if not l['historico']:return
        e=l['historico'].pop();gs=l['grupos']
        if e['tipo']=='leitura':gs[e['grupo']]['leitura']=e['anterior']
        else:gs[e['destino']]['membros'].remove(e['chave']);gs[e['origem']]['membros'].append(e['chave'])
        save(self.base/ident/'livro.json',l)
    def analise(self,ident,pagina):
        l=self.livro(ident); lookup={m:(k,g['leitura']) for k,g in l['grupos'].items() for m in g['membros']}
        freq=Counter(); pares=Counter(); texto=[]; anterior=None; pos=None
        for s in self.dados(ident,pagina)['simbolos']:
            k,v=lookup.get(pagina+'/'+s['id'],('?', ''))
            atual=(s['bloco'],s['linha'],s['palavra'])
            if pos!=atual: anterior=None;texto.append('\n' if pos is None or pos[:2]!=atual[:2] else ' ')
            if k!='?':
                freq[k]+=1
                if anterior:pares[(anterior,k)]+=1
            anterior=k if k!='?' else None;pos=atual;texto.append(v or '□')
        return {'frequencias':dict(freq),'arestas':[{'origem':a,'destino':b,'contagem':n} for (a,b),n in pares.items()],'transcricao':''.join(texto)}

    def importar_feedback_visual(self,ident,pagina,receipt):
        from .feedback_auditoria import attach_review
        return attach_review(self,ident,pagina,receipt)
    def sugerir_grade_visual(self,ident,pagina,caixa,linhas,colunas):
        """Explicit ROI in unrotated original image pixels; no training or semantic approval."""
        from .recorte_grade_revisao import propose
        if pagina not in self.paginas(ident): raise ValueError('page scope')
        raw=(self.base/ident/pagina/'original.bin').read_bytes()
        source_sha=hashlib.sha256(raw).hexdigest()
        if pagina!='p_'+source_sha: raise ValueError('source changed')
        im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
        if im is None or len(caixa)!=4 or any(type(q) is not int for q in caixa): raise ValueError('invalid ROI')
        x,y,X,Y=caixa
        if not (0<=x<X<=im.shape[1] and 0<=y<Y<=im.shape[0]): raise ValueError('invalid ROI')
        propostas=propose(im[y:Y,x:X],linhas,colunas)
        for q in propostas:
            if q['bbox']:
                a,b,c,d=q['bbox'];q['bbox']=[a+x,b+y,c+x,d+y]
        return {'source_sha256':source_sha,'roi':caixa,'propostas':propostas,'automatic_training':False,'semantic_approved':False}

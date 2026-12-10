"""Análise local de séries diagramáticas e pistas narrativas, sem traduções automáticas."""
import re, hashlib, json, uuid, unicodedata
from pathlib import Path
import cv2
import numpy as np
from .emblemas_cruzados import recortar, mascara
from .laboratorio import save

# Regras extensíveis; identificam conceitos em português, não decifram glifos.
REGRAS = {
 'desejo': r'\b(?:desej\w*|gostaria|queria|ganancia|cobica)\b',
 'tempestade': r'\b(?:tempestade|chuva)\b', 'ouro': r'\bouro\b',
 'invasao': r'\b(?:invadi\w*|invasao|invad\w*)\b', 'ataque': r'\b(?:atac\w*|guerra|saque\w*)\b',
 'rejeicao': r'\b(?:odi\w*|culp\w*|rejeit\w*|nao gostar)\b',
 'roubo': r'\b(?:roub\w*|furt\w*)\b', 'traicao': r'\btrai\w*\b',
 'morte': r'\b(?:mort\w*|mat\w*|morre\w*|tirou (?:a |sua )?vida)\b',
 'amor': r'\b(?:amava|amor|amou)\b', 'perda': r'\b(?:perd\w*|ruina)\b',
}

def normal(s):
    return ''.join(c for c in unicodedata.normalize('NFD',s.casefold()) if unicodedata.category(c)!='Mn')

def extrair_eventos(texto, marco):
    """Marco literal, único, escolhido pelo usuário. Sem marco inequívoco, não ordena."""
    if not isinstance(texto,str) or not texto.strip() or len(texto)>100000: raise ValueError('Informe narrativa de até 100 mil caracteres.')
    marco=marco.strip()
    ach=list(re.finditer(re.escape(marco),texto,re.IGNORECASE)) if marco else []
    limite=ach[0].end() if len(ach)==1 else None
    eventos=[]
    # Segmentar também na fronteira literal do marco, mantendo os offsets.
    partes=[(0,texto)] if limite is None else [(0,texto[:limite]),(limite,texto[limite:])]
    for base,parte in partes:
        for m in re.finditer(r'[^.!?;\n]+',parte):
            s=m.group().strip(' ,:');
            if not s: continue
            i=base+m.start()+m.group().find(s); j=i+len(s)
            tags=[k for k,p in REGRAS.items() if re.search(p,normal(s))]
            if not tags: continue
            fase='indeterminada' if limite is None else 'apos_marco' if i>=limite else 'antecedente_ou_marco'
            eventos.append(dict(id=f'E{i}',texto=s,intervalo=[i,j],conceitos=tags,fase=fase))
    return dict(marco=marco,estado_marco='unico' if limite is not None else 'ausente_ou_ambiguo',limite=limite,eventos=eventos,
                aviso='Ordem textual não comprova cronologia; regras lexicais não resolvem negação, correferência ou retrospectivas.')

def detectar_serie(im, caixa, quantidade, fracao=.52):
    if not isinstance(quantidade,int) or not 2<=quantidade<=50 or not .2<=fracao<=.8: raise ValueError('Quantidade 2–50; divisão 20–80%.')
    a=recortar(im,caixa); h,w=a.shape[:2]; H=round(h*fracao)
    if min(H,h-H)<12: raise ValueError('Região muito pequena.')
    propostas=[]
    for t in (.18,.25,.32):
        m=mascara(a,t)[:H].copy()
        # Exclusão de longas linhas do papel só na máscara de detecção.
        horizontal=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((1,max(15,w//5)),np.uint8))
        m[horizontal>0]=0
        n,_,st,_=cv2.connectedComponentsWithStats(m,8)
        cs=sorted([tuple(map(int,v[:4])) for v in st[1:] if v[3]>=.35*H and v[4]>=.003*H*H and v[2]>=.08*H and v[2]<w*.4],key=lambda v:v[0])
        propostas.append(cs)
    counts=[len(c) for c in propostas]
    out=dict(quantidade_esperada=quantidade,contagens=counts,caixa=list(caixa),fracao=fracao,itens=[],estado='revisar_segmentacao')
    if any(n!=quantidade for n in counts): return out
    cs=propostas[1]; centers=[x+bw/2 for x,y,bw,bh in cs]
    if any(abs((v[0]+v[2]/2)-c)>.15*H for pp in propostas for v,c in zip(pp,centers)):return out
    # Cada legenda recebe uma faixa limitada pelos pontos médios de figuras adjacentes.
    bounds=[0]+[round((u+v)/2) for u,v in zip(centers,centers[1:])]+[w]
    ih,iw=im.shape[:2]; x0=round(caixa[0]*iw); y0=round(caixa[1]*ih)
    def box(x,y,X,Y):return [(x0+x)/iw,(y0+y)/ih,(x0+X)/iw,(y0+Y)/ih]
    for i,(x,y,bw,bh) in enumerate(cs):
        out['itens'].append(dict(id=f'S{i+1:02}',posicao_visual=i+1,figura=box(x,y,x+bw,y+bh),legenda=box(bounds[i],H,bounds[i+1],h),significado=None,pronuncia=None))
    out['estado']='serie_candidata_revisavel'
    return out

def investigar(im,caixa,quantidade,texto,marco,fracao=.52,ordem='desconhecida',somente_males=False,pistas=''):
    if ordem not in ('desconhecida','esquerda_direita','direita_esquerda'):raise ValueError('Ordem inválida')
    serie=detectar_serie(im,caixa,quantidade,fracao)
    narrativa=extrair_eventos(texto,marco)
    adversos={'invasao','ataque','rejeicao','roubo','traicao','morte','perda'}
    for e in narrativa['eventos']:
        e['mal_candidato']=bool(adversos.intersection(e['conceitos'])) if e['fase']=='apos_marco' else False
    candidatos=[e['id'] for e in narrativa['eventos'] if e['fase']=='apos_marco' and (not somente_males or e['mal_candidato'])]
    # Janela ordinal condicional: assume que cada mal corresponde a uma cláusula
    # distinta, em ordem. Não exclui alternativas quando a hipótese falha.
    k=len(serie['itens']); m=len(candidatos)
    for it in serie['itens']:
        it['eventos_candidatos']=list(candidatos)
        it['janela_ordinal_condicional']=None
        if ordem!='desconhecida' and k and m>=k:
            i=it['posicao_visual']-1
            if ordem=='direita_esquerda':i=k-1-i
            it['janela_ordinal_condicional']=candidatos[i:m-k+i+1]
    # A janela nunca constitui confirmação ou tradução.
    return dict(versao=1,serie=serie,narrativa=narrativa,texto_fonte=texto,ordem_declarada=ordem,
                estado='hipoteses_nao_validadas',associacoes_confirmadas=[],pistas_usuario=str(pistas),somente_males=bool(somente_males),
                total_eventos_candidatos=len(candidatos), divergencia_quantidade=len(candidatos)!=quantidade,
                aviso='Nenhum evento foi traduzido ou vinculado individualmente por esta análise. Revisar ordem, contagem e sentido.')

def guardar(pasta,resultado,origem):
    pasta=Path(pasta); pasta.mkdir(parents=True,exist_ok=True)
    r=dict(resultado,origem=origem)
    arquivo=pasta/('narrativa_'+uuid.uuid4().hex+'.json');save(arquivo,r);return arquivo

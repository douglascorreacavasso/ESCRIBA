"""Atenuação experimental de pauta horizontal; preserva a imagem original."""
import cv2
import numpy as np


def atenuar(imagem, largura=81, sigma=4, intensidade=1.0):
    imagem=np.asarray(imagem)
    if imagem.dtype!=np.uint8 or imagem.ndim not in (2,3) or not imagem.size or (imagem.ndim==3 and imagem.shape[2] not in (3,4)):
        raise ValueError('Imagem uint8 inválida')
    if imagem.ndim==3:
        g=cv2.cvtColor(imagem,cv2.COLOR_BGR2GRAY)
    else:
        g=imagem
    if g.ndim!=2 or g.dtype!=np.uint8 or min(g.shape)<9:
        raise ValueError('Imagem uint8 inválida')
    if not isinstance(largura,(int,np.integer)) or isinstance(largura,(bool,np.bool_)) or largura<9 or largura%2==0 or largura>g.shape[1] or not np.isfinite(sigma) or not 0<sigma<=max(g.shape) or not 0<=intensidade<=1:
        raise ValueError('Parâmetros inválidos')
    c=cv2.subtract(cv2.GaussianBlur(g,(0,0),sigma),g)
    # Abertura horizontal retém apenas suporte contínuo na mesma linha.
    # Não é apropriada para pautas curvas, inclinadas ou linhas sem contraste.
    linha=cv2.morphologyEx(c,cv2.MORPH_OPEN,np.ones((1,largura),np.uint8))
    removido=np.minimum(c,np.rint(linha.astype(np.float32)*intensidade).astype(np.uint8))
    return {'contraste':c,'pauta_candidata':linha,'residual':c-removido,'removido':removido,'validado':False}


def atenuar_direcional(imagem, largura=51, angulos=(-8,-4,0,4,8), intensidade=.7):
    r=atenuar(imagem,largura,intensidade=0)
    c=r['contraste']
    if not angulos or len(angulos)>25 or any(not np.isfinite(a) or abs(a)>30 for a in angulos):
        raise ValueError('Ângulos inválidos')
    # Fechamento de lacunas de até 5 px antes de testar suporte longo.
    # A estimativa é limitada ao contraste existente, sem desenhar tinta.
    linha=np.zeros_like(c)
    for a in angulos:
        dy=round(np.tan(np.deg2rad(a))*(largura//2))
        k=np.zeros((2*abs(dy)+1,largura),np.uint8)
        cv2.line(k,(0,abs(dy)-dy),(largura-1,abs(dy)+dy),1,1)
        curta=np.zeros((3,5),np.uint8)
        cv2.line(curta,(0,1),(4,1),1,1)
        z=cv2.morphologyEx(c,cv2.MORPH_CLOSE,curta)
        suporte=cv2.morphologyEx(z,cv2.MORPH_OPEN,k)
        linha=np.maximum(linha,suporte)
    if not 0<=intensidade<=1: raise ValueError('Intensidade inválida')
    removido=np.minimum(c,np.rint(linha.astype(np.float32)*intensidade).astype(np.uint8))
    return dict(contraste=c,pauta_candidata=linha,residual=c-removido,removido=removido,validado=False)

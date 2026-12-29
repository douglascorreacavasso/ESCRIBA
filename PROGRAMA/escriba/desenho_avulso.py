"""A selected image, explicitly manual region; does not become a page or known glyph."""
from pathlib import Path
from types import SimpleNamespace
import hashlib,cv2,numpy as np
from .livro_digital import digest
from .desenho_simbolos import abrir
def preparar(base,arquivo):
    src=Path(arquivo);data=src.read_bytes()
    if not data or len(data)>40_000_000:raise ValueError('Imagem vazia ou maior que 40 MB')
    im=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR)
    if im is None or im.shape[0]*im.shape[1]>25_000_000:raise ValueError('Imagem inválida ou maior que 25 MP')
    sha=hashlib.sha256(data).hexdigest();folder=Path(base)/sha;folder.mkdir(parents=True,exist_ok=True)
    name='original.bin';dst=folder/name
    if dst.exists():
        if hashlib.sha256(dst.read_bytes()).hexdigest()!=sha:raise ValueError('Cópia de origem divergente')
    else:
        with dst.open('xb') as f:f.write(data)
    box=[0.,0.,1.,1.];h,w=im.shape[:2]
    ref={'arquivo':name,'sha256':sha}
    row={'id':digest([sha,box])[:24],'caixa':box,'pixels':[0,0,w,h],'grupo':None,'estado':'região manual integral — não reconhecida'}
    return SimpleNamespace(base=folder.resolve(),faces=[{'referencia':ref}],dados_digitais=lambda i:{'simbolos':[row]})
def escolher(parent,base):
    from tkinter import filedialog
    file=filedialog.askopenfilename(parent=parent,title='Escolher imagem para desenho manual',filetypes=[('Imagens','*.png *.jpg *.jpeg *.webp *.bmp *.tif')])
    if not file:return None
    return abrir(parent,preparar(base,file),0)

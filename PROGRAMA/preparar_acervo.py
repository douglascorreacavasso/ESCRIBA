"""Seleção conservadora de quadros nativos. Requer ffmpeg, OpenCV, numpy, Pillow."""
import argparse, hashlib, json, shutil, subprocess, tempfile
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def medidas(p):
    g=cv2.imread(str(p),cv2.IMREAD_GRAYSCALE)
    if g is None:raise ValueError('Imagem inválida')
    h,w=g.shape;c=g[int(h*.1):int(h*.9),int(w*.1):int(w*.9)]
    a=cv2.resize(c,(240,240),interpolation=cv2.INTER_AREA)
    sharp=float(cv2.Laplacian(a,cv2.CV_32F).var());contraste=float(np.percentile(a,95)-np.percentile(a,5))
    claro=float((a>248).mean());escuro=float((a<12).mean())
    score=sharp*(.5+min(contraste,100)/100)*(1-.65*claro)*(1-.65*escuro)
    v=cv2.resize(c,(64,64),interpolation=cv2.INTER_AREA).astype(np.float32);v=(v-v.mean())/max(float(v.std()),1.)
    d=cv2.dct(v)[:8,:8].flatten()[1:];bits=d>np.median(d)
    return score,sharp,contraste,v,bits

def proximo(a,b):
    return np.mean(a[4]!=b[4])<=.16 and float(np.mean(a[3]*b[3]))>=.86

def processar(video,out,intervalo):
    ident=sha(video);pref=ident[:12];rows=[];grupos=[]
    with tempfile.TemporaryDirectory(prefix='escriba_frames_') as td:
        t=Path(td)
        if shutil.which('ffmpeg'):
            subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-threads','2','-i',str(video),'-an','-vf',f'fps=1/{intervalo}:start_time=0:round=near','-q:v','2','-threads','2',str(t/'%06d.jpg')],check=True)
        else:
            cap=cv2.VideoCapture(str(video))
            try:
                fps=cap.get(cv2.CAP_PROP_FPS);n=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                if not cap.isOpened() or not np.isfinite(fps) or fps<=0 or n<=0:raise ValueError('Video sem indice de quadros utilizavel')
                i=0
                while round(i*intervalo*fps)<n:
                    cap.set(cv2.CAP_PROP_POS_FRAMES,round(i*intervalo*fps));ok,im=cap.read()
                    if not ok:raise ValueError('Falha ao extrair quadro '+str(i))
                    if not cv2.imwrite(str(t/f'{i+1:06d}.jpg'),im,[cv2.IMWRITE_JPEG_QUALITY,95]):raise ValueError('Falha ao gravar quadro')
                    i+=1
            finally:cap.release()
        for i,p in enumerate(sorted(t.glob('*.jpg'))):
            m=medidas(p);entry=(i,p,m)
            if grupos and (i-grupos[-1][0][0])*intervalo<=12 and proximo(m,grupos[-1][0][2]) and proximo(m,grupos[-1][-1][2]):grupos[-1].append(entry)
            else:grupos.append([entry])
        for j,grupo in enumerate(grupos):
            i,p,m=max(grupo,key=lambda x:x[2][0]);nome=f'{pref}_{j+1:04d}_{i*intervalo:07.2f}s.jpg';dest=out/'IMAGENS'/nome
            shutil.copy2(p,dest)
            rows.append(dict(arquivo='IMAGENS/'+nome,video=video.name,sha256_video=ident,tempo_amostragem_s=round(i*intervalo,3),grupo=j+1,quadros_grupo=len(grupo),intervalo_grupo_s=[round(grupo[0][0]*intervalo,3),round(grupo[-1][0]*intervalo,3)],nitidez=round(m[1],3),contraste=round(m[2],3),score=round(m[0],3),sha256=sha(dest)))
    return dict(video=video.name,sha256=ident,quadros_amostrados=sum(map(len,grupos)),selecionados=len(rows),intervalo_s=intervalo,imagens=rows)

def main():
    p=argparse.ArgumentParser();p.add_argument('origem',type=Path);p.add_argument('destino',type=Path);p.add_argument('--intervalo',type=float,default=2.);a=p.parse_args()
    if not .25<=a.intervalo<=10:p.error('Intervalo entre 0,25 e 10 segundos')
    out=a.destino.resolve();(out/'IMAGENS').mkdir(parents=True,exist_ok=True);(out/'ORIGINAIS').mkdir(exist_ok=True)
    vids=[];vistos=set();fotos=[];erros=[]
    for f in sorted(a.origem.iterdir()):
        if not f.is_file() or f.suffix.lower() not in {'.mp4','.mov','.avi','.mkv','.jpg','.jpeg','.png','.webp','.tiff','.bmp'}:continue
        try:
            h=sha(f)
            if h in vistos:continue
            vistos.add(h)
            if f.suffix.lower() in {'.mp4','.mov','.avi','.mkv'}:
                r=processar(f,out,a.intervalo);vids.append(r);print(f.name,r['quadros_amostrados'],r['selecionados'],flush=True)
            else:
                with Image.open(f) as im:im.verify()
                dest=out/'ORIGINAIS'/(h[:12]+'_'+f.name);shutil.copy2(f,dest);fotos.append(dict(arquivo=str(dest.relative_to(out)),origem=f.name,sha256=h))
        except Exception as e:erros.append(dict(arquivo=f.name,erro=str(e)));print(erros[-1],flush=True)
        (out/'MANIFESTO.json').write_text(json.dumps(dict(versao=1,videos=vids,fotos=fotos,erros=erros,aviso='Quadros selecionados por similaridade e nitidez relativa, não faces únicas. Tempos nominais de amostragem. Não é tradução ou revisão de cobertura.'),ensure_ascii=False,indent=2),encoding='utf8')
    print('TOTAL',sum(x['quadros_amostrados'] for x in vids),sum(x['selecionados'] for x in vids),len(fotos),len(erros),flush=True)
if __name__=='__main__':main()

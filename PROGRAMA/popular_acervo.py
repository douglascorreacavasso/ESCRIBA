"""Prepara base publica a partir de fontes locais e, se autorizado, publica via Git.
Nao solicita credenciais, nao usa force-push e nao envia outras pastas."""
import argparse, json, shutil, subprocess, sys, tempfile
from pathlib import Path
from preparar_acervo import processar, sha
from selecionar_quadros import perfil, semelhante
from PIL import Image
import cv2

EXT={'.jpg','.jpeg','.png','.webp','.bmp','.tif','.tiff','.mp4','.avi','.mov','.mkv'}
VIDEOS={'.mp4','.avi','.mov','.mkv'}
RAIZ=Path(__file__).resolve().parent.parent
DESTINO=RAIZ/'TREINAMENTO'/'ACERVO'

def preparar(origem,destino=None,progresso=print,cancelar=lambda:False):
    DESTINO=Path(destino or globals()['DESTINO']).resolve()
    DESTINO.parent.mkdir(parents=True,exist_ok=True)
    origem=Path(origem).resolve()
    if not origem.is_dir():raise ValueError('Selecione a pasta de videos e fotos.')
    if (DESTINO/'PROCESSAR').exists():raise ValueError('Acervo ja existe. Preserve-o; nao sobrescreva a base.')
    cv2.setNumThreads(2)
    with tempfile.TemporaryDirectory(prefix='escriba-acervo-') as td:
        tmp=Path(td);(tmp/'IMAGENS').mkdir()
        base=tmp/'ACERVO';quadros=base/'PROCESSAR'/'QUADROS';fotos=base/'PROCESSAR'/'FOTOS_ORIGINAIS';reserva=base/'RESERVA'
        for d in (quadros,fotos,reserva):d.mkdir(parents=True)
        videos=[];originais=[];vistos=set();grupos=[]
        for f in sorted(origem.iterdir()):
            if not f.is_file() or f.is_symlink() or f.suffix.lower() not in EXT:continue
            if cancelar():raise InterruptedError('Preparação interrompida; os originais estão preservados.')
            h=sha(f)
            if h in vistos:continue
            vistos.add(h);progresso('Preparando '+f.name)
            if f.suffix.lower() in VIDEOS:
                r=processar(f,tmp,2.);g=[];ref=None
                def flush():
                    if not g:return
                    best=max(g,key=lambda x:x['score'])
                    for v in g:
                        src=tmp/v['arquivo'];dest=(quadros if v is best else reserva)/src.name
                        shutil.move(src,dest);v['arquivo']=dest.relative_to(base).as_posix()
                    grupos.append(dict(video=f.name,principal=best['arquivo'],tempo=best['tempo_amostragem_s'],sha256=best['sha256'],alternativas=[v['arquivo'] for v in g if v is not best]))
                for v in r['imagens']:
                    curr=perfil(tmp/v['arquivo'])
                    if g and v['tempo_amostragem_s']-g[0]['tempo_amostragem_s']<=12 and semelhante(ref,curr):g.append(v)
                    else:flush();g=[v];ref=curr
                flush();videos.append(r)
            else:
                with Image.open(f) as im:im.verify()
                dest=fotos/(h[:12]+'_'+f.name);shutil.copy2(f,dest)
                originais.append(dict(arquivo=dest.relative_to(base).as_posix(),origem=f.name,sha256=h))
        if not videos and not originais:raise ValueError('Nenhuma fonte reconhecida na pasta selecionada.')
        for nome,obj in [('MANIFESTO.json',dict(versao=1,videos=videos,fotos=originais,erros=[],aviso='Capturas nao equivalem a faces fisicas.')),('PRIORIDADE.json',dict(versao=1,grupos=grupos))]:
            (base/nome).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
        for v in [*originais,*(q for r in videos for q in r['imagens'])]:
            if sha(base/v['arquivo'])!=v['sha256']:raise ValueError('Hash divergente')
        # Copiar primeiro para staging no mesmo volume do repositorio.
        stage=DESTINO.with_name('ACERVO.tmp')
        if stage.exists():raise ValueError('Staging anterior presente; revise-o antes de continuar.')
        shutil.copytree(base,stage)
        if DESTINO.exists():
            if set(p.name for p in DESTINO.iterdir())-{'README.md','.gitignore'}:raise ValueError('Destino nao vazio; staging preservado')
            for n in ('README.md','.gitignore'):
                if (DESTINO/n).exists():shutil.copy2(DESTINO/n,stage/n);(DESTINO/n).unlink()
            DESTINO.rmdir()
        stage.rename(DESTINO)
    progresso('Base preparada: '+str(DESTINO))
    return DESTINO

def git(*args,capture=False):
    r=subprocess.run(['git','-C',str(RAIZ),*args],check=True,text=True,capture_output=capture)
    return r.stdout.strip() if capture else None

def publicar():
    if not (DESTINO/'MANIFESTO.json').is_file() or not (DESTINO/'PROCESSAR').is_dir():raise ValueError('Base ausente.')
    if git('branch','--show-current',capture=True)!='main':raise ValueError('Publicacao requer a branch main.')
    remote=git('remote','get-url','origin',capture=True).rstrip('/')
    if remote.removesuffix('.git') not in ('https://github.com/douglascorreacavasso/ESCRIBA','git@github.com:douglascorreacavasso/ESCRIBA','ssh://git@github.com/douglascorreacavasso/ESCRIBA'):raise ValueError('Remote origin nao corresponde ao ESCRIBA oficial.')
    git('fetch','origin','main')
    if git('rev-parse','HEAD',capture=True)!=git('rev-parse','origin/main',capture=True):raise ValueError('HEAD diverge de origin/main; sincronize antes de publicar para nao enviar commits alheios.')
    # Somente manifesto e imagens do acervo; jamais bancos, resultados ou credenciais.
    paths=['TREINAMENTO/ACERVO/PROCESSAR','TREINAMENTO/ACERVO/RESERVA','TREINAMENTO/ACERVO/MANIFESTO.json','TREINAMENTO/ACERVO/PRIORIDADE.json']
    paths=[x for x in paths if (RAIZ/x).exists()]
    for x in paths:
        if (RAIZ/x).is_dir():
            for f in (RAIZ/x).rglob('*'):
                if f.is_file() and (f.is_symlink() or f.suffix.lower() not in EXT-VIDEOS):raise ValueError('Arquivo inesperado no acervo: '+str(f))
    git('add','--',*paths)
    if git('status','--porcelain','--',*paths,capture=True):
        git('commit','--only','-m','ESCRIBA: publicar corpus de manuscrito autorizado','--',*paths)
    git('push','origin','main')
    print('Publicacao concluida. Confira a pasta TREINAMENTO/ACERVO no GitHub.')

def main():
    p=argparse.ArgumentParser();p.add_argument('--origem',type=Path);p.add_argument('--publicar',action='store_true');a=p.parse_args()
    if not (DESTINO/'PROCESSAR').is_dir():
        origem=a.origem
        if origem is None:
            import tkinter as tk
            from tkinter import filedialog
            w=tk.Tk();w.withdraw();s=filedialog.askdirectory(title='Escolha SOMENTE a pasta das fotos e videos do manuscrito');w.destroy()
            if not s:return 1
            origem=Path(s)
        preparar(origem)
    if a.publicar:publicar()
    else:
        print('Base local pronta. Para publicar no repositorio publico, execute com --publicar.')
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print('ERRO:',e,file=sys.stderr);sys.exit(1)

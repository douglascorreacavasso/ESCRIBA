"""Empacotamento reproduzível da IA. Rede somente na compilação oficial."""
import hashlib,json,shutil,tempfile,urllib.request,zipfile
from pathlib import Path,PurePosixPath

DEST=Path(__file__).resolve().parents[1]/'dist'/'ESCRIBA'/'IA_LOCAL'
HF='https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/9217f5db79a29953eb74d5343926648285ec7e67/'
LLAMA='https://github.com/ggml-org/llama.cpp/releases/download/b13043/'
MODEL=('qwen2.5-0.5b-instruct-q4_k_m.gguf',491400032,'74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db')
RUNTIMES={
 'cpu':('llama-b13043-bin-win-cpu-x64.zip',25633911,'cda6bd83045242f4d1490bc7ff7bf44720db61e71175d23a67c7a86cc5d57886'),
 'vulkan':('llama-b13043-bin-win-vulkan-x64.zip',38686035,'d5a066fc096a97da4e26a37050bdcdaa18404f596dc59d147a771db0be13fc87')
}

def baixar(url,dest,size,sha):
    print('Obtendo',dest.name,flush=True)
    h=hashlib.sha256();total=0
    tmp=dest.with_suffix(dest.suffix+'.tmp')
    try:
        with urllib.request.urlopen(url,timeout=90) as src,tmp.open('wb') as f:
            while b:=src.read(1024*1024):
                total+=len(b)
                if total>size:raise ValueError('Arquivo excede tamanho fixado')
                h.update(b);f.write(b)
        if total!=size or h.hexdigest()!=sha:raise ValueError('Integridade divergente: '+url)
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)

def licenca(url,dest,blob):
    with urllib.request.urlopen(url,timeout=30) as r:data=r.read(100000)
    h=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    if h!=blob:raise ValueError('Licença não corresponde à revisão fixada')
    dest.write_bytes(data)

def extrair(zpath,dest):
    dest.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(zpath) as z:
        rows=[x for x in z.infolist() if not x.is_dir()]
        cli=[x for x in rows if PurePosixPath(x.filename).name.lower()=='llama-completion.exe']
        if len(cli)!=1:raise ValueError('Runtime oficial sem llama-completion único')
        parent=PurePosixPath(cli[0].filename).parent
        # Preserva DLLs do runtime e avisos de terceiros; não distribui ferramentas redundantes.
        seen=set()
        for info in rows:
            p=PurePosixPath(info.filename);name=p.name
            if p.is_absolute() or '..' in p.parts or '\\' in info.filename:raise ValueError('Entrada ZIP inválida')
            notice=any(x in name.lower() for x in ('license','licence','notice','copyright'))
            if not (notice or (p.parent==parent and (name.lower().endswith('.dll') or info==cli[0]))):continue
            target=dest/('licencas' if notice else '')/name
            if str(target).casefold() in seen:raise ValueError('Nome duplicado no ZIP')
            seen.add(str(target).casefold());target.parent.mkdir(parents=True,exist_ok=True)
            with z.open(info) as f,target.open('wb') as out:shutil.copyfileobj(f,out)
    if not (dest/'llama-completion.exe').is_file():raise ValueError('Runtime incompleto')

def main():
    if not (DEST.parent/'ESCRIBA.exe').is_file():raise ValueError('Compile primeiro o aplicativo')
    if DEST.exists():raise ValueError('Destino de build já existe; use compilação limpa')
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td);stage=tmp/'IA_LOCAL';stage.mkdir()
        baixar(HF+MODEL[0],stage/'modelo.gguf',MODEL[1],MODEL[2])
        licenca(HF+'LICENSE',stage/'LICENSE-QWEN.txt','6634c8cc3133b3848ec74b9f275acaaa1ea618ab')
        licenca('https://raw.githubusercontent.com/ggml-org/llama.cpp/6606b17dd38199a6320ea788536ab14007ebe60c/LICENSE',stage/'LICENSE-LLAMA.txt','e7dca554bcb802f98408383a864404e3aa4eacca')
        for backend,(name,size,sha) in RUNTIMES.items():
            z=tmp/name;baixar(LLAMA+name,z,size,sha);extrair(z,stage/'runtime'/backend)
        (stage/'PROVENIENCIA.json').write_text(json.dumps(dict(modelo={'url':HF+MODEL[0],'bytes':MODEL[1],'sha256':MODEL[2],'licenca':'Apache-2.0'},runtime={'versao':'b13043','licenca':'MIT','fonte':'https://github.com/ggml-org/llama.cpp/tree/6606b17dd38199a6320ea788536ab14007ebe60c','arquivos':{k:dict(url=LLAMA+v[0],bytes=v[1],sha256=v[2]) for k,v in RUNTIMES.items()}}),indent=2),encoding='utf8')
        shutil.copytree(stage,DEST)
    print('IA local incorporada; sem download durante a execução.',flush=True)
if __name__=='__main__':main()

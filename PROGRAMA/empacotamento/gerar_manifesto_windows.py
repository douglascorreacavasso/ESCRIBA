"""Gera inventário SHA256 e regras de instalação incremental para Inno Setup."""
import hashlib,json,shutil
from pathlib import Path

P=Path(__file__).resolve().parent
PROG=P.parent
RAIZ=PROG.parent
DIST=PROG/'dist'/'ESCRIBA'
SEED=PROG/'dist'/'ACERVO_OFICIAL'
VERSAO='2.4.24'
EXT={'.jpg','.jpeg','.png','.webp','.bmp','.tif','.tiff'}

def hash_file(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def quoted(s):
    if '"' in s or "'" in s or '\r' in s or '\n' in s:raise ValueError('Nome não suportado: '+s)
    return s

def main():
    if not (DIST/'ESCRIBA.exe').is_file():raise ValueError('Aplicativo ainda não compilado')
    if not (DIST/'IA_LOCAL'/'modelo.gguf').is_file():raise ValueError('Modelo local ausente na distribuição 2.4.24')
    ac=RAIZ/'TREINAMENTO'/'ACERVO'
    counts={}
    SEED.mkdir(parents=True,exist_ok=True)
    for sub,esperado in [('PROCESSAR/QUADROS',943),('PROCESSAR/FOTOS_ORIGINAIS',35),('RESERVA',28)]:
        src=ac/sub;files=sorted(p for p in src.rglob('*') if p.is_file() and p.suffix.lower() in EXT and not p.is_symlink())
        counts[sub]=len(files)
        if len(files)!=esperado:raise ValueError(f'Acervo incompleto: {sub}: {len(files)} != {esperado}')
        for f in files:
            dest=SEED/sub/f.relative_to(src);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,dest)
    for n in ('MANIFESTO.json','PRIORIDADE.json','SELECAO_RAPIDA.json','LEIA-ME.txt'):
        if (ac/n).is_file():shutil.copy2(ac/n,SEED/n)
    shutil.copy2(RAIZ/'TREINAMENTO'/'ancoras_faces.json',SEED/'ancoras_faces.json')
    # O conteúdo do usuário e os checkpoints jamais integram o manifesto de instalação.
    (DIST/'versao.json').write_text(json.dumps({'versao':VERSAO,'acervo':sum(counts.values())},indent=2),encoding='utf8')
    rows=[];entries=[]
    for root,kind,destbase in [(DIST,'app','{app}'),(SEED,'acervo','{localappdata}\\ESCRIBA\\ACERVO_OFICIAL')]:
        for f in sorted(root.rglob('*')):
            if not f.is_file():continue
            rel=quoted(str(f.relative_to(root)).replace('/','\\'))
            parent=str(Path(rel.replace('\\','/')).parent).replace('/','\\')
            dest=destbase if parent=='.' else destbase+'\\'+parent
            sha=hash_file(f);size=f.stat().st_size
            src=quoted(str(f.relative_to(PROG)).replace('/','\\'))
            flags='ignoreversion' if kind=='app' else 'ignoreversion uninsneveruninstall'
            # Inno expande a constante no código, sem comparar por data ou versão do DLL.
            target=destbase+'\\'+rel
            entries.append(f'Source: "..\\{src}"; DestDir: "{dest}"; Flags: {flags}; Check: PrecisaCopiar(\'{target}\', \'{sha}\', \'{kind}\')')
            rows.append({'tipo':kind,'arquivo':rel.replace('\\','/'),'sha256':sha,'bytes':size})
    manifest={'versao':VERSAO,'acervo':counts,'arquivos':rows}
    (P/'arquivos_incrementais.iss').write_text('\n'.join(entries)+'\n',encoding='utf-8-sig')
    (P/'manifesto_instalacao.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
    print('Arquivos do aplicativo:',sum(x['tipo']=='app' for x in rows),'imagens:',sum(counts.values()),'total:',len(rows))
if __name__=='__main__':main()

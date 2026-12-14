"""Exporta relatórios da investigação sem enviar dados pela rede."""
import hashlib,shutil,json,os
from pathlib import Path
from .runtime_paths import clones,preferencias
from .retroativo import SAIDA,gravar

NOMES=('RELATORIO.json','RECONCILIACAO_FACES.json','capturas.json','recorrencias.json','grafos.json','CORRELACOES_TEXTUAIS.json','TEXTOS_PRIORITARIOS.json','CORPUS_PROVISORIO.json','RELATORIO_LINGUISTICO.json','LIVRO_DIGITAL.json','LIVRO_DIGITAL.zip','CATALOGO_SIMBOLOS.json','EVIDENCIAS_EXECUCAO.json','EVIDENCIAS_EXECUCAO.zip','RECUPERACAO_MULTIVISTA.json','RECUPERACAO_MULTIVISTA.zip','LEITURA_MULTIVISTA.json','PISTAS_CONTEXTUAIS.json','FAMILIAS_EXPERIMENTAIS.json','GRAMATICA_CONCORRENTE.json','HIPOTESES_ESCRITA.json','COMPARACAO_GRAFICA_EXTERNA.json','GRAFO_EVIDENCIAS.json')
def repositorio():
    escolhido=preferencias().get('destino')
    if escolhido:return Path(escolhido) if Path(escolhido).is_dir() else None
    for p in [*Path(__file__).resolve().parents,*clones()]:
        if (p/'PROGRAMA'/'main.py').is_file() and (p/'TREINAMENTO').is_dir():return p
    return None

def exportar(base,repo=None):
    base=Path(base).resolve();repo=Path(repo or repositorio() or '.').resolve()
    if not repo.is_dir():raise ValueError('Selecione uma pasta de destino existente.')
    origem=base/SAIDA
    if not origem.is_dir():raise ValueError('Ainda nao existem resultados nessa pasta.')
    files=[origem/n for n in NOMES if (origem/n).is_file()]
    files += [base/n for n in ('ANCORAS_SEMANTICAS.json','TRANSCRICAO_REVISADA.json','REVISOES_FACES.json','REVISOES_DESENHO.json') if (base/n).is_file()]
    if not files:raise ValueError('Nenhum relatorio disponivel.')
    # Identificador do corpus, não do computador; não sobrescreve outras bases.
    key=hashlib.sha256(str(base).encode()).hexdigest()[:12]
    raiz=repo/'TREINAMENTO'/'RESULTADOS_INVESTIGACAO' if (repo/'PROGRAMA'/'main.py').is_file() and (repo/'TREINAMENTO').is_dir() else repo/'RESULTADOS_INVESTIGACAO'
    dest=raiz/('RELATORIOS_'+key)
    if dest.is_relative_to(origem):raise ValueError('O destino não pode ficar dentro dos resultados originais.')
    dest.mkdir(parents=True,exist_ok=True)
    registros=[]
    for src in files:
        h=hashlib.sha256()
        parts=[]
        if src.stat().st_size<=90_000_000:
            p=dest/src.name;tmp=p.with_suffix('.tmp')
            shutil.copyfile(src,tmp)
            with tmp.open('rb') as f:
                for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
            os.replace(tmp,p);parts.append(p.name)
        else:
            with src.open('rb') as f:
                for i in range(1,100000):
                    b=f.read(64*1024*1024)
                    if not b:break
                    h.update(b);p=dest/(src.name+f'.parte-{i:04d}.bin');tmp=p.with_suffix('.tmp');tmp.write_bytes(b);os.replace(tmp,p);parts.append(p.name)
        registros.append(dict(arquivo=src.name,bytes=src.stat().st_size,sha256=h.hexdigest(),partes=parts))
    gravar(dest/'MANIFESTO_EXPORTACAO.json',{'arquivos':registros,'aviso':'Exportacao local. Nenhum commit/push efetuado; revisar antes de publicar. Correspondencias candidatas nao sao traducoes.'})
    return dest

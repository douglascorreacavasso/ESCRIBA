"""Prepare new ESCRIBA OCR candidate from pinned local code and external models.
Reads only source files listed in SOURCE-PINS; no manuscripts or private history."""
import argparse,hashlib,json,shutil
from pathlib import Path
R=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--escriba-programa',type=Path,required=True);p.add_argument('--factory-repos-root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
a=p.parse_args();dest=a.output.resolve()
if dest.exists():raise SystemExit('Use diretório novo, sem sobrescrever.')
s=json.loads((R/'SOURCE-PINS.json').read_text('utf8'));pins=json.loads((R/'FACTORY-PINS.json').read_text('utf8'))
exe=Path(shutil.which('tesseract') or '');model=exe.parent/'tessdata'/'por.traineddata'
if not exe.is_file() or hashlib.sha256(exe.read_bytes()).hexdigest()!=s['Tesseract']['exe_sha256'] or not model.is_file() or hashlib.sha256(model.read_bytes()).hexdigest()!=s['Tesseract']['por_sha256']:raise SystemExit('Runtime/por.traineddata incompatível; nenhum download automático.')
g=a.factory_repos_root.resolve();d={'F-brica-de-Receitas':next(x for x in g.iterdir() if x.name.startswith('F') and x.name.endswith('brica de Receitas')),'F-brica-de-Regras':next(x for x in g.iterdir() if x.name.startswith('F') and x.name.endswith('brica de Regras')),'FABRICA_DE_FORMULAS':g/'FABRICA_DE_FORMULAS','Fabrica_Metacognicao':g/'Fabrica_Metacognicao'}
pending=[]
for path,sha in s['native'].items():
 b=(a.escriba_programa/path).read_bytes()
 if hashlib.sha256(b).hexdigest()!=sha:raise SystemExit('Pin de fonte ESCRIBA divergente: '+path)
 pending.append((path,b))
for pin in pins:
 b=(d[pin['repo']]/pin['path']).read_bytes()
 if hashlib.sha256(b).hexdigest()!=pin['sha256'] or hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()!=pin['blob']:raise SystemExit('Pin fábrica divergente: '+pin['dest'])
 pending.append(('factories/'+pin['dest'],b))
dest.mkdir()
for path,b in pending:
 f=dest/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b)
for n in ('adapter.py','oracle.py','benchmark.py','demo.py','SOURCE-PINS.json','FACTORY-PINS.json','PORTABLE-CONTRACT.json','LAUNCH-ESCRIBA-OCR-QA.cmd'):
 if (R/n).exists():shutil.copy2(R/n,dest/n)
print('Candidata isolada criada: ',dest)
print('python -B benchmark.py gera apenas fixtures sintéticas próprias.')


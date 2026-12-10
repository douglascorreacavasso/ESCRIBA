import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.dicionario import Dicionario
class Mock:
 def __init__(self,base):
  self.base=base; self.reads=[]; self.bookreads=0
 def livro(self,b):
  self.bookreads+=1
  return {'grupos':{'A':{'membros':['p1/a','p2/a']}}}
 def paginas(self,b):return ['p1','p2']
 def dados(self,b,p):
  self.reads.append(p)
  return {'simbolos':[dict(id='a',bloco=0,linha=0,palavra=0)]}
with tempfile.TemporaryDirectory() as tmp:
 base=Path(tmp);(base/'b').mkdir();lab=Mock(base);d=Dicionario(lab,'b')
 for i in range(100):d.registrar(['A'],'teste','controle',.9,'validado_usuario')
 lab.bookreads=0
 assert len(d.historico())==100 and lab.bookreads==1
 lab.bookreads=0
 assert d.traduzir('p1')['texto']=='teste'
 assert lab.reads==['p1'] and lab.bookreads==2
print('Auditoria M7.9: cache de assinaturas e leitura restrita à página aprovados')

"""Contexto sintético: duas formas distintas no treino e uma nova na reserva."""
import sys,copy,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.contextos_componentes import investigar,vizinhos
from escriba.livro_digital import digest
from escriba.correlacao_textual import caixa
ls=[];tr=[];te=[];classes={};atrib={}
def add(f,i,g,ctx,sig,dest,cl):
    sha=(str(f)*64)[:64];b=[.2,.1,.3,.2] if i==0 else [.6,.1,.7,.2]
    x=b[0];left=[x-.1,.1,x,.2];right=[b[2],.1,b[2]+.1,.2]
    occ=digest([sha,caixa(b)])[:24]
    ls.append(dict(id=f+str(i),captura='1:'+sha+':imagem',face_candidata=f,
        tokens=[ctx[0],g,ctx[1]],caixas=[left,b,right]))
    for j,k in enumerate(sig):
        ident=f+str(i)+'_'+str(j)
        dest.append(dict(id=ident,ocorrencia=occ,face_candidata=f,sha256_fonte=sha,caixa=b,grupo=g,caixa_grade=[j,1,j+2,5]))
        cl[ident]=k
add('A',0,'G1',('L','R'),['C','X'],tr,classes)
add('B',0,'G2',('L','R'),['C','Y'],tr,classes)
add('D',0,'G3',('L','R'),['C','Z'],te,atrib)
add('D',1,'G4',('K','T'),['W','Z'],te,atrib)
c={'linhas':ls};old=json.dumps(c)
r=investigar(c,tr,te,classes,atrib)
assert r['padroes_testados']==1 and r['reserva_elegivel']==1 and r['reserva_com_evidencia']==1,r
assert r['padroes_com_assinatura_nova']==1 and len(r['controles'])==39 and r['traducoes_confirmadas']==0,r
assert json.dumps(c)==old
bad=copy.deepcopy(c);bad['linhas'][2]['tokens'][0]=None
r=investigar(bad,tr,te,classes,atrib);assert r['reserva_elegivel']==0,r
bad=copy.deepcopy(c);bad['linhas'][2]['caixas'][0]=[.01,.1,.02,.2]
r=investigar(bad,tr,te,classes,atrib);assert r['reserva_elegivel']==0,r
bad=copy.deepcopy(c);bad['linhas'].append(copy.deepcopy(bad['linhas'][2]))
r=investigar(bad,tr,te,classes,atrib);assert r['recusas_reserva']['local_ausente_ou_ambiguo']==1,r
assert investigar(None,tr,te,classes,atrib)['estado']=='aguarda_corpus'
assert investigar(c,tr,te,classes,atrib,lambda:True) is None
print('Contextos: identidade, vizinhos contíguos, formas inéditas, 39 controles e pausa OK')

import tempfile, hashlib
from pathlib import Path
import cv2,numpy as np
from escriba.mesa_traducao import Mesa, comparar, sugerir, assinatura, iou

def main():
    cv2.setNumThreads(1)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d); im=np.full((400,600,3),255,np.uint8)
        cv2.circle(im,(100,100),28,(0,0,0),4);cv2.circle(im,(350,100),28,(0,0,0),4);cv2.rectangle(im,(100,230),(150,300),(0,0,0),4)
        f=p/'orig.png';cv2.imwrite(str(f),im);sha=hashlib.sha256(f.read_bytes()).hexdigest();m=Mesa(p/'db',f)
        a=m.marcar([.115,.17,.22,.33],'símbolo'); b=m.marcar([.53,.17,.64,.33],'símbolo');m.hipotese(a['id'],'círculo','controle sintético','função');assert m.investigar_hipoteses(b['id'])[0]['texto']=='círculo'
        c=m.scan();assert len(c['pares'])>=2 and c['so_programa'];n=len(m.dados['auto']);m.scan();assert len(m.dados['auto'])==n
        m.ensinar(a['id']);assert len(m.exemplos())==1;assert sugerir(assinatura(m.im,b['caixa']),m.exemplos())['tipo']=='símbolo'
        m.traco(a['id'],[(.13,.2),(.15,.19),(.19,.21)]);assert len(m.exemplos())==0;m.ensinar(a['id'],True);assert m.exemplos()[0]['fonte']=='traço humano'
        m.reclassificar(a['id'],'desenho');assert not m.exemplos();m.ensinar(a['id']);m.excluir(a['id']);assert not m.exemplos()
        cand=next(x for x in m.dados['auto'] if x['estado']=='pendente');m.revisar(cand['id'],False);m.scan();assert m.get(cand['id'])['estado']=='rejeitada'
        cand=next(x for x in m.dados['auto'] if x['estado']=='pendente');h=m.revisar(cand['id'],True,'símbolo');assert m.get(cand['id'])['estado']=='aceita' and h['origem'].startswith('revisão')
        m2=Mesa(p/'db',f);assert m2.get(cand['id'])['estado']=='aceita';assert m2.dados['hipoteses'][0]['texto']=='círculo';assert hashlib.sha256(f.read_bytes()).hexdigest()==sha
        for i in range(100):
            x=i/1000; box=[.1+x,.1,.2+x,.2];a={'id':'h','caixa':box,'tipo':'texto'};b={'id':'a','caixa':box,'tipo':'símbolo'};c={'id':'a2','caixa':box,'tipo':'símbolo'};r=comparar([a],[b,c]);assert len(r['pares'])==1 and len(r['so_programa'])==1 and not r['pares'][0]['tipo_igual']
        v=[.1]*144;assert sugerir(v,[{'id':'a','tipo':'texto','descritor':v},{'id':'b','tipo':'símbolo','descritor':v}])['ambiguo']
    print('OK: fluxo persistente, 100 controles de pareamento, revisão, aprendizagem, hipóteses, original intacto')
if __name__=='__main__':main()

import tempfile, hashlib
from pathlib import Path
import cv2,numpy as np
from escriba.mesa_traducao import Mesa
from escriba import mesa_investigacao as v

def main():
    cv2.setNumThreads(1)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d);im=np.full((300,600,3),255,np.uint8);cv2.circle(im,(100,100),30,(0,0,0),4);cv2.circle(im,(350,100),30,(0,0,0),4);cv2.rectangle(im,(100,210),(150,260),(0,0,0),4)
        f=p/'a.png';cv2.imwrite(str(f),im);m=Mesa(p/'db',f);sha=m.sha
        a=m.marcar([.10,.19,.24,.46],'indefinido');b=m.marcar([.51,.19,.65,.46],'misto');c=m.marcar([.15,.68,.27,.90],'símbolo');A,B,C=[q['id'] for q in (a,b,c)]
        assert a['certeza']=='não sei' and b['certeza']=='provável'
        v.qualificar(m,A,'identificação visual revisada','sem saber leitura',[.105,.2,.24,.46]);v.contexto(m,'Sua mulher o matou para ficar com o ouro.','algum trecho da página','conteúdo indireto');v.contexto(m,'energia','região selecionada','assunto geral',C)
        m.hipotese(C,'energia','hipótese independente');v.relacionar(m,A,B,'variação caligráfica');r,_=v.investigar(m)
        assert len(r['alvos'])==3 and r['base_visual']==3 and r['traducoes_confirmadas']==0
        assert r['contextos_separados'][0]['regiao'] is None and 'traicao' in [x['conceito'] for x in r['contextos_separados'][0]['inferencias_indiretas']]
        assert r['contextos_separados'][1]['hipoteses_para_confrontar'][0]['regiao']==C
        assert next(q for q in r['alvos'][0]['comparacoes'] if q['regiao']==B)['revisao_visual']=='variação caligráfica'
        v.relacionar(m,A,B,'formas diferentes');r,_=v.investigar(m,A);assert next(q for q in r['alvos'][0]['comparacoes'] if q['regiao']==B)['estado']=='rejeitada visualmente'
        im[0,0]=0;g=p/'b.png';cv2.imwrite(str(g),im);m2=Mesa(p/'db',g);x=m2.marcar([.10,.19,.24,.46],'indefinido');r,_=v.investigar(m2,x['id']);assert any(q['sha256']==sha for q in r['alvos'][0]['comparacoes'])
        m.excluir(A);r,_=v.investigar(m2,x['id']);assert not any(q['regiao']==A for q in r['alvos'][0]['comparacoes'])
        m2.traco(x['id'],[(.12,.3),(.14,.25),(.2,.3)]);v.qualificar(m2,x['id'],'provável','curva corrigida');v.investigar(m2)
        try:v.qualificar(m2,x['id'],'provável','',[.16,.2,.25,.45]);raise AssertionError('perda de traço')
        except ValueError:pass
        assert hashlib.sha256(f.read_bytes()).hexdigest()==sha
        assert Mesa(p/'db',f).dados['contextos'][0]['regiao'] is None
        for i in range(100):
            t=v.contexto(m,'talvez ataque','página inteira','resumo aproximado');assert t['regiao'] is None and t['traducao_confirmada'] is None;v.retirar_contexto(m,t['id'])
        assert len([x for x in m.dados['contextos'] if x['estado']=='ativo'])==2
        # Analysis without human marks uses automatic candidates.
        m3=Mesa(p/'isolado',g);m3.scan();r,_=v.investigar(m3);assert r['alvos'] and all(x['significado'] is None for x in r['alvos'])
    print('OK: 100 controles de escopo/revogação + fluxo visual, revisão, inferência, cruzamento de faces, exclusão, sem atribuição automática')
if __name__=='__main__':main()

import collections,csv,html,json,pathlib,sqlite3
root=pathlib.Path(__file__).resolve().parent
m=json.loads((root/'MANIFESTO.json').read_text(encoding='utf8'))
raw={x['sha256']:x for v in m['videos'] for x in v['imagens']}
vidorder={v['video']:i for i,v in enumerate(m['videos'])}
checkpoint=json.loads((root/'CHECKPOINT_RECONCILIACAO.json').read_text(encoding='utf8'))
native=root/'_ESCRIBA_RETROATIVO'/'RECONCILIACAO_FACES.json'
dbpath=root/'_ESCRIBA_RETROATIVO'/'reconciliacao.sqlite3'
groups=[]; pend=[]; conflicts=0
with sqlite3.connect(dbpath.as_uri()+'?mode=ro&immutable=1',uri=True) as db:
  records=list(db.execute('select a,b,r from pares'))
  states=collections.Counter()
  eq=collections.defaultdict(dict); det=collections.defaultdict(dict); examined=collections.Counter()
  for a,b,r in records:
    x=json.loads(r); states[x['estado']]+=1; examined[a]+=1; examined[b]+=1
    if x['estado']=='vista_equivalente': eq[a][b]=x; eq[b][a]=x
    elif x['estado']=='detalhe_candidato':
      if x['cobertura_a']<x['cobertura_b']-.15: det[b][a]=x
      elif x['cobertura_b']<x['cobertura_a']-.15: det[a][b]=x
if native.is_file() and checkpoint.get('estado')=='concluido_com_revisao':
  result=json.loads(native.read_text(encoding='utf8'))
  for g in result['grupos']:
    groups.append(dict(ref=g['referencia']['sha256'],vistas=[x['sha256'] for x in g['vistas']],detalhes=[x['sha256'] for x in g['detalhes']],origem='reconciliacao nativa completa'))
  pend=[x['sha256'] for x in result.get('detalhes_sem_referencia',[])]
  conflicts=len(result.get('conflitos',[]))
else:
  # Revisao provisoria: vies explicito de pares testados. Agrupamento estrela,
  # nao transitivo e nenhum hash non-testado ganha identidade por ausencia.
  assigned=set()
  for a in sorted(raw,key=lambda a:(-len(eq[a]),-raw[a]['score'],a)):
    if a in assigned: continue
    b=[k for k in sorted(eq[a]) if k in raw and k not in assigned]
    groups.append(dict(ref=a,vistas=[a]+b,detalhes=[],origem='pares nativos parcialmente medidos'))
    assigned.update([a]+b)
  # Evita absorver detalhes que sejam referencias emparelhadas a outra fonte.
  reference_of={a:g['ref'] for g in groups for a in g['vistas']}
  conflicts=sum(1 for a in eq for b in eq[a] if a<b and reference_of.get(a)!=reference_of.get(b))
groups.sort(key=lambda g:min((vidorder[raw[x]['video']],raw[x]['tempo_amostragem_s']) for x in g['vistas'] if x in raw))
rows=[]; cards=[]
def esc(a):return html.escape(str(a),quote=True)
def sample(a):
  x=raw[a]; return (f'<a href="{esc(x["arquivo"])}"><img loading="lazy" src="{esc(x["arquivo"])}"></a>'
  f'<small>{esc(x["video"])} | {x["tempo_amostragem_s"]:.0f}s | score {x["score"]:.1f}</small>')
for g in groups:
  ref=g['ref']; x=raw[ref]
  direct=[eq[ref][k] for k in g['vistas'] if k!=ref and k in eq[ref]]
  criteria='vista equivalente candidata' if direct else 'isolada: sem equivalencia direta confirmada'
  min_ink=min((v.get('tinta',0) for v in direct),default=None)
  rows.append(dict(grupo='CAND_'+ref[:16],video=x['video'],segundos=x['tempo_amostragem_s'],arquivo=x['arquivo'],sha256=ref,vistas=len(g['vistas']),detalhes=len(g['detalhes']),pares_testados=examined[ref],criterio=criteria,tinta_minima=min_ink,origem=g['origem'],folha='',face='',ordem='',validado=False))
  alts=''.join(f'<div>{sample(a)}</div>' for a in g['vistas'][1:]+g['detalhes'] if a in raw)
  cards.append(f'<article data-video="{esc(x["video"])}" data-sha="{ref}" data-views="{len(g["vistas"])}"><h3>CAND_{ref[:16]} | {len(g["vistas"])} vistas, {len(g["detalhes"])} detalhes</h3>{sample(ref)}<p>{esc(criteria)} | pares testados: {examined[ref]} | tinta mínima: {min_ink}</p><details><summary>Ver demais capturas</summary>{alts or "Nenhuma nesta rodada"}</details><label>Folha <input data-folha type="number" min="1" max="100"></label><label>Face <select data-face><option></option><option>frente</option><option>verso</option></select></label><label>Ordem <input type="number" min="1" max="200" data-ordem></label><label><input type="checkbox" data-confirm>Confirmei visualmente somente a imagem de referência</label><label><input type="checkbox" data-foto>Solicitar foto nova</label></article>')
with (root/'GRUPOS_CANDIDATOS.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=';');w.writeheader();w.writerows(rows)
summary=dict(estado=checkpoint.get('estado'),pares=len(records),estados=dict(states),grupos=len(groups),grupos_multiplas_vistas=sum(len(g['vistas'])>1 for g in groups),grupos_isolados=sum(len(g['vistas'])==1 for g in groups),detalhes_pendentes=len(pend),conflitos=conflicts,confirmados=0,ordem='ordem temporal de fontes, nao ordem de folhas',aviso='Candidatos por correspondencia, sem inferir identidade fisica. Nenhuma face confirmada. Ausencia de par positivo nao e prova de folha unica ou faltante.')
(root/'RESUMO_GRUPOS.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
opts=''.join(f'<option>{esc(v)}</option>' for v in vidorder)
header=f'<h1>ESCRIBA — Grupos de revisão do livro</h1><p>{len(records)}/{checkpoint.get("pares_planejados","?")} pares nativos analisados. {len(groups)} grupos candidatos, não páginas. Ordem de vídeos e tempo, não ordem do livro. Não descarte isolados. Revise só a imagem de referência para cada confirmação.</p>'
page='''<!doctype html><html lang="pt-BR"><meta charset=utf-8><title>ESCRIBA — Grupos privados</title><style>body{background:#101925;color:#e7f1ff;font:14px system-ui;margin:20px}header{position:sticky;top:0;background:#163047;padding:10px;z-index:1}main{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:10px}article{background:#24374b;padding:8px;display:grid;gap:7px}img{width:100%;height:250px;object-fit:contain;background:#09131e}label{display:block}details div{display:grid}small{color:#a3c9e8}input{width:68px}input[type=checkbox]{width:auto}[hidden]{display:none!important}</style><header>'''+header+'<select id="vid"><option value="">Todos os vídeos</option>'+opts+'''</select><label><input id="multi" type="checkbox" checked>Somente grupos com várias vistas</label><button id="save">Exportar revisões ESCRIBA (JSON)</button><button id="photo">Exportar pedido de novas fotos</button><span id="cnt"></span></header><main>'''+''.join(cards)+'''</main><script>const cards=[...document.querySelectorAll('article')],vid=document.querySelector('#vid'),multi=document.querySelector('#multi');function filter(){let n=0;for(let a of cards){a.hidden=!!((vid.value&&vid.value!==a.dataset.video)||(multi.checked&&+a.dataset.views<2));if(!a.hidden)n++}document.querySelector('#cnt').textContent=' '+n+' grupos visíveis'}vid.onchange=multi.onchange=filter;filter();function download(name,obj){let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(obj,null,2)],{type:'application/json'}));a.download=name;a.click()}document.querySelector('#save').onclick=()=>{let data=[],seen=new Set();for(let a of cards.filter(x=>x.querySelector('[data-confirm]').checked)){let folha=+a.querySelector('[data-folha]').value,face=a.querySelector('[data-face]').value,ordem=+a.querySelector('[data-ordem]').value;if(folha<1||folha>100||!face||ordem<1||ordem>200||seen.has(ordem)){alert('Confira folha, face e ordem única antes da exportação.');return}seen.add(ordem);data.push({sha256:a.dataset.sha,face:'folha_'+folha+'_'+face,ordem})}download('REVISOES_FACES.json',data)};document.querySelector('#photo').onclick=()=>download('FOTOS_NOVAS_SOLICITADAS.json',cards.filter(a=>a.querySelector('[data-foto]').checked).map(a=>({sha256:a.dataset.sha,video:a.dataset.video,arquivo:a.querySelector('a').getAttribute('href'),folha:a.querySelector('[data-folha]').value,face:a.querySelector('[data-face]').value})));</script></html>'''
(root/'REVISAO_GRUPOS.html').write_text(page,encoding='utf8')
print(json.dumps(summary,ensure_ascii=True))

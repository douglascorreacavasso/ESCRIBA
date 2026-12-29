"""Entrada desktop e CLI para a investigação automática."""
import argparse, json, sys, threading, sqlite3
from contextlib import closing
from pathlib import Path
from queue import Queue, Empty
from escriba.retroativo import executar as executar_motor, SAIDA, inventario
from escriba.reconciliacao_automatica import reconciliar, fontes, atomic
from escriba.runtime_paths import acervos, raiz_usuario, icone, logs, acervo_pesquisado, guardar_preferencias
from escriba.tema import aplicar,GOLD
from escriba.correlacao_textual import executar as aprofundar
from escriba.texto_prioritario import executar as priorizar
from escriba.linguistica_autonoma import executar as linguistica
from escriba.exportacao import exportar,repositorio
from escriba.livro_digital import gerar as gerar_livro_digital
from escriba.evidencias_execucao import Sessao,janela
from escriba.multivista import executar as recuperar_multivista
from escriba.leitura_multivista import executar as ler_multivista
from escriba.pistas_contextuais import executar as investigar_pistas
from escriba.familias_experimentais import executar as investigar_familias
from escriba.gramatica_concorrente import executar as comparar_gramatica
from escriba.hipoteses_escrita import executar as testar_escrita
from escriba.grafo_evidencias import executar as integrar_evidencias
from escriba.referencias_graficas import executar as comparar_referencias,abrir_importacao
import os

def base_padrao():
    preferido=acervo_pesquisado()
    if preferido and next(fontes(preferido),None) is not None:return preferido
    for base in acervos():
        if (base/'PROCESSAR').is_dir() and next(fontes(base),None) is not None:return base
    return None

def executar(pasta, intervalo=2., cancelar=lambda:False, progresso=print, repetir=False, exaustiva=False):
    pasta=Path(pasta).resolve()
    if not pasta.is_dir():raise ValueError('Pasta inexistente')
    if not any(t in ('imagem','video') for t,_ in inventario(pasta)):raise ValueError('Não foram encontradas imagens ou vídeos. Prepare ou selecione o acervo primeiro.')
    out=pasta/SAIDA;out.mkdir(exist_ok=True)
    with closing(sqlite3.connect(out/'pipeline.lock.sqlite3',timeout=0)) as lock:
        try:lock.execute('BEGIN IMMEDIATE')
        except sqlite3.OperationalError as e:raise RuntimeError('A análise já está em execução nesta pasta.') from e
        progresso('Etapa 1/5 — reconciliando capturas e faces candidatas')
        r=reconciliar(pasta,cancelar,progresso,exaustiva=exaustiva,repetir_erros=repetir)
        if cancelar():return dict(estado='pausado',capturas=0,retomadas=0,pares_candidatos=0,erros=[],estados_capturas={},estados_grafos={})
        progresso('Etapa 2/5 — investigando as imagens e filas existentes')
        z=executar_motor(pasta,intervalo,cancelar,progresso,repetir)
        z['reconciliacao']={k:r[k] for k in ('estado','faces_fisicas_esperadas','faces_confirmadas','grupos_candidatos','capturas','pares_planejados','pares_medidos','pares_retomados','pares_novos','pares_com_erro','pares_possiveis','pares_prioritarios','modo_busca','percentual_pares','grupos_isolados','inventario_delta','alternativa_inversa','alternativa_orb') if k in r}
        if r.get('inventario_delta',{}).get('ausentes'):
            z['erros'].append({'fase':'inventario','motivo':'Fontes da investigação anterior ausentes; consultar inventario_delta.'})
            z['estado']='fila_esgotada_com_pendencias'
        if r.get('erros') or r.get('alternativa_inversa',{}).get('erros') or r.get('alternativa_orb',{}).get('erros') or any(x.get('estado')=='erro' for x in r.get('links',[])):
            z['erros'].append({'fase':'reconciliacao','motivo':'Consultar RECONCILIACAO_FACES.json'})
            if z['estado']!='pausado':z['estado']='fila_esgotada_com_pendencias'
        if not cancelar():
            progresso('Etapa 3/5 — correlacionando sequências gráficas e referências de faces')
            try:
                c=aprofundar(out,cancelar,progresso)
                z['correlacao_textual']={k:v for k,v in c.items() if k not in ('grupos','sequencias')}
                if c.get('estado')=='aguarda_evidencia':z['estado']='fila_esgotada_com_pendencias'
            except Exception as e:
                z['erros'].append({'fase':'correlacao_textual','motivo':str(e)})
                z['estado']='fila_esgotada_com_pendencias'
        if not cancelar():
            fase_textos(pasta,out,z,cancelar,progresso)
        if cancelar():z['estado']='pausado'
        atomic(out/'RELATORIO.json',z)
        return z


def fase_textos(base,out,z,cancelar,progresso):
    progresso('Etapa 4/5 — aprofundamento textual seletivo com checkpoints')
    z.pop('linguistica',None)
    z.pop('livro_digital',None)
    z.pop('multivista',None)
    z.pop('leitura_multivista',None)
    z.pop('pistas_contextuais',None)
    z.pop('familias_experimentais',None)
    z.pop('gramatica_concorrente',None)
    z.pop('hipoteses_escrita',None)
    z.pop('referencias_graficas',None)
    z.pop('grafo_evidencias',None)
    z.pop('texto_prioritario',None)
    pronto=False
    try:
        r=priorizar(base,out,cancelar,progresso)
        z['texto_prioritario']={k:v for k,v in r.items() if k not in ('grupos','sequencias','variantes_caligraficas','recuperacao_descritores','segmentacao_grafica')}
        vr=r.get('variantes_caligraficas',{})
        z['texto_prioritario']['variantes_caligraficas']=dict({k:v for k,v in vr.items() if k!='propostas'},propostas=len(vr.get('propostas',[])))
        rec=r.get('recuperacao_descritores',{})
        z['texto_prioritario']['recuperacao_descritores']={k:v for k,v in rec.items() if k!='itens'}
        seg=r.get('segmentacao_grafica',{})
        z['texto_prioritario']['segmentacao_grafica']={k:v for k,v in seg.items() if k!='itens'}
        pronto=r.get('estado')=='concluido_com_revisao'
        if not pronto or r.get('erros') or rec.get('erros') or seg.get('erros'):z['estado']='fila_esgotada_com_pendencias'
    except Exception as e:
        z['erros'].append({'fase':'texto_prioritario','motivo':str(e)})
        z['estado']='fila_esgotada_com_pendencias'
    if pronto and not cancelar():
        fase_linguistica(base,out,z,cancelar,progresso)
    elif not cancelar():z['linguistica']={'estado':'aguarda_evidencia','motivo':'Fase textual não concluída nesta execução'}
    if cancelar():z['estado']='pausado'

def fase_linguistica(base,out,z,cancelar,progresso):
    progresso('Etapa 5/5 — laboratório linguístico autônomo')
    r={}
    try:
        r=linguistica(base,out,cancelar,progresso)
        z['linguistica']={k:v for k,v in r.items() if k!='etapas'}
        z['linguistica']['etapas']={a:v.get('estado') for a,v in r.get('etapas',{}).items()}
        rz=r.get('etapas',{}).get('gramatica',{}).get('raizes_distribucionais',{})
        z['linguistica']['raizes']={k:v for k,v in rz.items() if k!='candidatos'}
        ctx=r.get('etapas',{}).get('contextos',{})
        lex=ctx.get('lexico_localizado',{})
        leitura=r.get('etapas',{}).get('validacao',{}).get('leitura_experimental',{})
        z['linguistica']['leitura_experimental']={k:leitura[k] for k in ('estado','base','alternativa','contagens','traducoes_confirmadas') if k in leitura}
        z['linguistica']['semantica']=dict(candidatos_revisao=ctx.get('candidatos_revisao_total',0),ancoras_aceitas=lex.get('ancoras_aceitas',0),sequencias_ancoradas=lex.get('sequencias_ancoradas',0),interpretacoes_concorrentes=lex.get('interpretacoes_concorrentes',0))
        if r['estado'] in ('aguarda_evidencia','fila_linguistica_com_pendencias'):z['estado']='fila_esgotada_com_pendencias'
    except Exception as e:
        z['erros'].append({'fase':'linguistica','motivo':str(e)})
        z['estado']='fila_esgotada_com_pendencias'
    if not cancelar() and r.get('estado') in ('fila_linguistica_esgotada','fila_linguistica_com_pendencias'):
        try:
            progresso('Livro digital — reconstruindo formas nas coordenadas originais')
            rr=json.loads((out/'RECONCILIACAO_FACES.json').read_text(encoding='utf8'))
            c=json.loads((out/'CORPUS_PROVISORIO.json').read_text(encoding='utf8'))
            z['livro_digital']=gerar_livro_digital(base,out,rr,c,cancelar,progresso)
            if z['livro_digital'].get('erros'):z['estado']='fila_esgotada_com_pendencias'
            elif not cancelar() and z['livro_digital'].get('estado')!='pausado':
                try:
                    progresso('Referências gráficas — comparando recortes com amostras documentadas')
                    z['referencias_graficas']=comparar_referencias(base,out,rr,cancelar,progresso,corpus=c)
                    if z['referencias_graficas'].get('erros_referencias') or z['referencias_graficas'].get('recortes_recusados'):z['estado']='fila_esgotada_com_pendencias'
                except Exception as e:
                    z['erros'].append({'fase':'referencias_graficas','motivo':str(e)})
                    z['estado']='fila_esgotada_com_pendencias'
                progresso('Multivista — recuperando traços com duas fotografias de apoio')
                z['multivista']=recuperar_multivista(base,out,rr,cancelar,progresso)
                if z['multivista'].get('erros'):z['estado']='fila_esgotada_com_pendencias'
                if not cancelar() and z['multivista'].get('estado')!='pausado':
                    progresso('Leitura multivista — comparando símbolos recuperados e sequências concorrentes')
                    prior=json.loads((out/'TEXTOS_PRIORITARIOS.json').read_text(encoding='utf8'))
                    z['leitura_multivista']=ler_multivista(base,out,c,prior,cancelar,progresso)
                    if z['leitura_multivista'].get('erros'):z['estado']='fila_esgotada_com_pendencias'
                    if not cancelar() and z['leitura_multivista'].get('estado')!='pausado':
                        try:
                            novas=json.loads((out/'LEITURA_MULTIVISTA.json').read_text(encoding='utf8'))['propostas']
                            multi=novas;fam={}
                            try:
                                z['familias_experimentais']=investigar_familias(out,c,prior,novas,cancelar,progresso)
                                if not cancelar() and z['familias_experimentais']['estado']!='pausado':
                                    fam=json.loads((out/'FAMILIAS_EXPERIMENTAIS.json').read_text(encoding='utf8'))
                                    novas=novas+fam['propostas_grupos_existentes']
                            except Exception as e:
                                z['erros'].append({'fase':'familias_experimentais','motivo':str(e)})
                                z['estado']='fila_esgotada_com_pendencias'
                            if not cancelar() and fam:
                                try:z['gramatica_concorrente']=comparar_gramatica(out,c,prior,multi,fam,cancelar,progresso)
                                except Exception as e:
                                    z['erros'].append({'fase':'gramatica_concorrente','motivo':str(e)})
                                    z['estado']='fila_esgotada_com_pendencias'
                            if not cancelar() and fam:
                                try:z['hipoteses_escrita']=testar_escrita(base,out,c,prior,multi,fam,cancelar,progresso)
                                except Exception as e:
                                    z['erros'].append({'fase':'hipoteses_escrita','motivo':str(e)})
                                    z['estado']='fila_esgotada_com_pendencias'
                            if not cancelar():z['pistas_contextuais']=investigar_pistas(base,out,rr,c,prior,novas,cancelar,progresso)
                            if z.get('pistas_contextuais',{}).get('erro_ancoras'):z['estado']='fila_esgotada_com_pendencias'
                            if not cancelar():
                                try:z['grafo_evidencias']=integrar_evidencias(out,rr,c,z,cancelar,progresso)
                                except Exception as e:
                                    z['erros'].append({'fase':'grafo_evidencias','motivo':str(e)})
                                    z['estado']='fila_esgotada_com_pendencias'
                        except Exception as e:
                            z['erros'].append({'fase':'pistas_contextuais','motivo':str(e)})
                            z['estado']='fila_esgotada_com_pendencias'
        except Exception as e:
            z['erros'].append({'fase':'livro_digital','motivo':str(e)})
            z['estado']='fila_esgotada_com_pendencias'
    if cancelar():z['estado']='pausado'

def abrir(parent=None, pasta=None):
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    w=tk.Toplevel(parent) if parent is not None else tk.Tk()
    w.withdraw()
    w.title('ESCRIBA | Investigação automática');w.geometry('1190x820');w.minsize(1000,720)
    aplicar(w)
    if icone():
        try:w.iconbitmap(default=str(icone()))
        except tk.TclError:pass
    q=Queue();stop=threading.Event();st={'rodando':False,'fechando':False,'evidencia':None,'fase_evidencia':None}
    origem=tk.StringVar(master=w,value=str(base_padrao() or pasta or ''));intervalo=tk.StringVar(master=w,value='2');retry=tk.BooleanVar(master=w,value=False);exaustiva=tk.BooleanVar(master=w,value=True);prints=tk.BooleanVar(master=w,value=True)
    mast=ttk.Frame(w,style='Mast.TFrame',padding=(20,12));mast.pack(fill='x')
    marca=ttk.Frame(mast,style='Mast.TFrame');marca.pack(side='left',fill='x',expand=True)
    ttk.Label(marca,text='ESCRIBA  /  Investigação',style='Mast.TLabel').pack(anchor='w')
    ttk.Label(marca,text='ACERVO  •  RECONSTRUÇÃO  •  CORRELAÇÃO DE INSCRIÇÕES',style='MastSub.TLabel').pack(anchor='w')
    from escriba.frameless import install
    install(w,mast,(marca,*marca.winfo_children()))
    tk.Frame(w,bg=GOLD,height=3).pack(fill='x')
    footer=ttk.Frame(w,padding=(16,4));footer.pack(side='bottom',fill='x')
    box=ttk.Frame(w,padding=12);box.pack(fill='both',expand=True)
    ttk.Label(box,text='01  Fonte de investigação',style='Section.TLabel').pack(anchor='w')
    ttk.Label(box,text='O acervo existente é localizado automaticamente. Se estiver ausente, use Preparar acervo.\nAs fontes são preservadas. Cada captura tem checkpoint local.').pack(anchor='w',pady=10)
    row=ttk.Frame(box);row.pack(fill='x');ent=ttk.Entry(row,textvariable=origem);ent.pack(side='left',fill='x',expand=True)
    def escolher():
        p=filedialog.askdirectory(parent=w,initialdir=origem.get() or str(Path.home()))
        if p:origem.set(p);guardar_preferencias(acervo=p);ler_anterior()
    pick=ttk.Button(row,text='Selecionar pasta',command=escolher);pick.pack(side='left',padx=6)
    destvar=tk.StringVar(master=w,value=str(repositorio() or ''))
    dr=ttk.Frame(box);dr.pack(fill='x',pady=(5,0))
    ttk.Label(dr,text='Pasta externa de resultados:').pack(side='left')
    ttk.Entry(dr,textvariable=destvar,state='readonly').pack(side='left',fill='x',expand=True,padx=6)
    def escolher_destino():
        p=filedialog.askdirectory(parent=w,title='Escolha a pasta externa de resultados',initialdir=destvar.get() or str(Path.home()))
        if p:guardar_preferencias(destino=p);destvar.set(p)
    destino_btn=ttk.Button(dr,text='Escolher destino',command=escolher_destino);destino_btn.pack(side='left')
    row2=ttk.Frame(box);row2.pack(fill='x',pady=8);ttk.Label(row2,text='Amostragem de vídeo (segundos):').pack(side='left');spin=ttk.Spinbox(row2,from_=.25,to=60,increment=.25,textvariable=intervalo,width=7);spin.pack(side='left',padx=8)
    chk=ttk.Checkbutton(row2,text='Repetir tarefas com erro',variable=retry);chk.pack(side='left')
    busca=ttk.Checkbutton(box,text='Investigação intensiva: comparar TODOS os pares de fotos (pode levar muitas horas)',variable=exaustiva);busca.pack(anchor='w')
    capturar=ttk.Checkbutton(box,text='Registrar prints da janela ESCRIBA (somente local; revise antes de publicar)',variable=prints);capturar.pack(anchor='w')
    ttk.Label(box,text='02  Mesa de investigação',style='Section.TLabel').pack(anchor='w')
    cards=ttk.Frame(box);cards.pack(fill='x',pady=5)
    metricas={}
    for label in ('Capturas','Faces candidatas','Grupos gráficos','Sequências'):
        card=ttk.Frame(cards,style='Card.TFrame',padding=(14,6));card.pack(side='left',fill='x',expand=True,padx=3)
        v=tk.StringVar(master=w,value='—');metricas[label]=v
        ttk.Label(card,textvariable=v,style='Metric.TLabel').pack(anchor='w')
        ttk.Label(card,text=label,style='Card.TLabel').pack(anchor='w')
    resumo_ling=tk.StringVar(master=w,value='Linguística: aguardando resultados')
    painel_ling=tk.Text(box,height=4,wrap='word',state='disabled',font=('Segoe UI',9),relief='flat')
    painel_ling.pack(fill='x',pady=(4,0))
    def mostrar_resumo(*args):
        painel_ling.configure(state='normal');painel_ling.delete('1.0','end');painel_ling.insert('1.0',resumo_ling.get());painel_ling.configure(state='disabled')
    resumo_ling.trace_add('write',mostrar_resumo);mostrar_resumo()
    def atualizar_metricas(v):
        rec=v.get('reconciliacao',{});corr=v.get('texto_prioritario') or v.get('correlacao_textual',{})
        for label,valor in [('Capturas',v.get('capturas')),('Faces candidatas',rec.get('grupos_candidatos')),('Grupos gráficos',corr.get('grupos_graficos')),('Sequências',corr.get('sequencias_recorrentes'))]:
            metricas[label].set(str(valor) if valor is not None else '—')
        vr=v.get('texto_prioritario',{}).get('variantes_caligraficas',{});l=v.get('linguistica',{});co=l.get('cobertura',{});et=l.get('etapas',{});rz=l.get('raizes',{});se=l.get('semantica',{});dec=l.get('planejador',[]);ia=[x for x in dec if x.get('estado')=='ia_local']
        resumo_ling.set(f"Linguística: {len(et)} etapas registradas | {l.get('linhas_provisorias',0)} linhas provisórias | {co.get('tokens_identificados',0)} unidades agrupadas | {co.get('componentes_sem_grupo',co.get('lacunas',0))} sem grupo | {co.get('quebras_espaciais','—')} quebras espaciais | {vr.get('propostas','—')} variantes propostas (não incorporadas) | {v.get('texto_prioritario',{}).get('recuperacao_descritores',{}).get('recuperados','—')} descritores recuperados (candidatos) | {v.get('texto_prioritario',{}).get('segmentacao_grafica',{}).get('regioes_com_propostas','—')} regiões com cortes candidatos | {len(l.get('pendencias',[]))} bloqueios | unidades no cenário alternativo: {l.get('leitura_experimental',{}).get('alternativa',{}).get('unidades','—')} | raízes candidatas com novas formas: {rz.get('candidatos_com_repeticao_nova','—')} | pistas localizadas: {se.get('ancoras_aceitas','—')} | regiões para revisão: {se.get('candidatos_revisao','—')} | IA: {len(ia)} decisões ({ia[-1].get('backend','local') if ia else 'sem inferência nesta rodada'})" if l else 'Linguística: aguardando resultados')
    status=ttk.Label(box,text='Acervo pronto para iniciar.' if base_padrao() else 'Se a base ainda não contém fotos, prepare o acervo de vídeos ou selecione a pasta original.',wraplength=790);status.pack(anchor='w',pady=8)
    bar=ttk.Progressbar(box,mode='indeterminate');bar.pack(fill='x')
    historico=tk.Text(box,height=5,wrap='word',state='disabled',font=('Consolas',9));historico.pack(fill='both',expand=True,pady=6)
    def registrar_status(texto):
        status.configure(text=texto)
        historico.configure(state='normal');historico.insert('end',texto+'\n')
        if int(historico.index('end-1c').split('.')[0])>300:historico.delete('1.0','101.0')
        historico.see('end');historico.configure(state='disabled')
        s=st.get('evidencia')
        if s:
            try:s.evento('progresso',texto)
            except OSError as e:status.configure(text='Falha no diário: '+str(e))
            fase=texto.split(' — ',1)[0] if texto.startswith('Etapa ') else None
            if fase and fase!=st['fase_evidencia']:
                st['fase_evidencia']=fase
                capturar_evidencia(fase,True)
    def capturar_evidencia(motivo,forcar=False,final=False):
        s=st.get('evidencia')
        if s:
            try:
                w.update_idletasks();s.captura(lambda:janela(w),motivo,forcar,final)
            except OSError as e:status.configure(text='Falha no registro de evidência: '+str(e))
    def finalizar_evidencia(estado,v=None):
        s=st.get('evidencia')
        if s:
            try:
                capturar_evidencia(estado,True,True)
                campos={k:v[k] for k in ('capturas','retomadas','reconciliacao','livro_digital','multivista','leitura_multivista','pistas_contextuais','familias_experimentais','gramatica_concorrente','hipoteses_escrita','referencias_graficas','grafo_evidencias','novas_traducoes_confirmadas') if k in v} if isinstance(v,dict) else {}
                if isinstance(v,dict):
                    l=v.get('linguistica',{});campos['linguistica']={k:l[k] for k in ('estado','cobertura','leitura_experimental','semantica') if k in l}
                s.concluir(estado,campos)
            except Exception as e:
                if isinstance(v,dict):v['aviso_evidencias']=str(e)
                status.configure(text='Falha ao consolidar evidências: '+str(e))
            finally:st['evidencia']=None
    def resultado_pasta():
        p=Path(origem.get().strip()).expanduser()/SAIDA
        if not p.is_dir():raise ValueError('Ainda não existe uma pasta de resultados para este acervo.')
        return p
    def abrir_resultados():
        try:
            p=resultado_pasta()
            if sys.platform=='win32':os.startfile(str(p))
            else:
                import subprocess
                subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(p)])
        except Exception as e:messagebox.showerror('ESCRIBA',str(e),parent=w)
    def exportar_resultados():
        if st['rodando']:return
        try:
            repo=repositorio()
            if repo is None:
                path=filedialog.askdirectory(parent=w,title='Selecione a pasta externa de resultados')
                if not path:return
                repo=Path(path);guardar_preferencias(destino=str(repo));destvar.set(str(repo))
            dest=exportar(Path(origem.get()),repo)
            messagebox.showinfo('Exportação local concluída',f'Relatórios copiados para:\n{dest}\n\nRevise os arquivos antes de compartilhar.',parent=w)
        except Exception as e:messagebox.showerror('ESCRIBA',str(e),parent=w)
    def ler_anterior():
        try:
            p=resultado_pasta()/'RELATORIO.json'
            v=json.loads(p.read_text(encoding='utf8'));atualizar_metricas(v)
            status.configure(text='Resultado anterior: '+v['estado'])
            bar.configure(mode='determinate',maximum=100,value=0 if v['estado']=='pausado' else 100)
        except (OSError,ValueError,KeyError):pass

    ttk.Label(box,text='Etapas: reconciliar faces, investigar imagens, correlacionar, aprofundar textos e testar hipóteses linguísticas.\nA investigação termina ao esgotar a fila automática.\nTraduções e fonemas sem evidência ficam pendentes, não são inventados.').pack(anchor='w',pady=12)
    def iniciar(apenas_correlacao=False):
        if st['rodando']:return
        try:
            p=Path(origem.get().strip()).expanduser();i=float(intervalo.get().replace(',','.'));r=retry.get();ex=exaustiva.get()
            if not origem.get().strip() or not p.is_dir() or not .25<=i<=60:raise ValueError('Escolha uma pasta e um intervalo de 0,25 a 60 segundos.')
        except (ValueError,OSError) as e:messagebox.showerror('ESCRIBA',str(e),parent=w);return
        guardar_preferencias(acervo=str(p.resolve()))
        st['modo']='linguística' if apenas_correlacao else 'completa'
        st['fase_evidencia']=None
        try:st['evidencia']=Sessao(p/SAIDA,st['modo']+(' intensiva' if ex and not apenas_correlacao else ''),prints.get())
        except OSError as e:messagebox.showerror('ESCRIBA','Não foi possível criar o diário: '+str(e),parent=w);return
        stop.clear();st['rodando']=True;bar.configure(mode='indeterminate',value=0);bar.start(15)
        for b in (start,prep,ent,pick,spin,chk,busca,capturar,deep,exp,destino_btn,ref_btn):b.configure(state='disabled')
        pause.configure(state='normal');status.configure(text='Retomando pesquisa linguística…' if apenas_correlacao else 'Inventariando fontes…')
        capturar_evidencia('inicio',True)
        def run():
            try:
                if apenas_correlacao:
                    out=p/SAIDA
                    with closing(sqlite3.connect(out/'pipeline.lock.sqlite3',timeout=0)) as lock:
                        lock.execute('BEGIN IMMEDIATE')
                        z=json.loads((out/'RELATORIO.json').read_text(encoding='utf8'))
                        # Elimina somente erros de fases que serão executadas novamente.
                        z['erros']=[e for e in z.get('erros',[]) if e.get('fase') not in ('correlacao_textual','texto_prioritario','linguistica','livro_digital')]
                        if not z.get('reconciliacao') or not z.get('capturas'):
                            raise ValueError('Pré-análise incompleta. Use Iniciar / continuar análise primeiro.')
                        z['estado']='fila_esgotada_com_pendencias' if z['erros'] or z.get('estados_capturas',{}).get('erro') or z.get('estados_grafos',{}).get('erro') or z.get('estados_grafos',{}).get('aguarda_evidencia') else 'fila_automatica_esgotada'
                        c=aprofundar(out,stop.is_set,lambda s:q.put(('status',s)))
                        z['correlacao_textual']={k:v for k,v in c.items() if k not in ('grupos','sequencias')}
                        if stop.is_set():z['estado']='pausado'
                        elif c['estado']=='aguarda_evidencia':z['estado']='fila_esgotada_com_pendencias'
                        if not stop.is_set():fase_textos(p,out,z,stop.is_set,lambda s:q.put(('status',s)))
                        atomic(out/'RELATORIO.json',z)
                else:z=executar(p,i,stop.is_set,lambda s:q.put(('status',s)),r,exaustiva=ex)
                q.put(('fim',z))
            except Exception as e:
                import traceback
                with (logs()/'investigacao.log').open('a',encoding='utf8') as f:f.write(traceback.format_exc()+'\n')
                q.put(('erro',str(e)))
        threading.Thread(target=run,daemon=True).start()
    def preparar():
        if st['rodando']:return
        src=filedialog.askdirectory(parent=w,title='Selecione a pasta com as fotos e vídeos do manuscrito')
        if not src:return
        dst=raiz_usuario()/'ACERVO'
        if (dst/'PROCESSAR').exists():
            messagebox.showinfo('ESCRIBA','Já existe um acervo local preparado. Ele será reutilizado.',parent=w)
            origem.set(str(dst));return
        stop.clear();st['rodando']=True;bar.configure(mode='indeterminate',value=0);bar.start(15)
        for b in (start,prep,ent,pick,spin,chk,busca,capturar,deep,exp,destino_btn,ref_btn):b.configure(state='disabled')
        pause.configure(state='normal')
        def run():
            try:
                from popular_acervo import preparar as montar
                p=montar(src,dst,lambda s:q.put(('status',s)),stop.is_set)
                q.put(('preparado',str(p)))
            except Exception as e:
                import traceback
                with (logs()/'investigacao.log').open('a',encoding='utf8') as f:f.write(traceback.format_exc()+'\n')
                q.put(('erro',str(e)))
        threading.Thread(target=run,daemon=True).start()
    def pausar():stop.set();status.configure(text='Pausando após a tarefa atual…')
    def fechar():
        if st['fechando']:return
        if st['rodando']:
            if not messagebox.askyesno('Voltar ao laboratório','Pausar a análise após a tarefa atual e voltar à tela principal? Os checkpoints serão preservados.',parent=w):return
            st['fechando']=True;pausar();voltar.configure(state='disabled')
        else:w.destroy()
    def poll():
        try:
            for _ in range(100):
                t,v=q.get_nowait()
                if t=='status':registrar_status(v);continue
                if t=='fim':
                    atualizar_metricas(v)
                    registrar_status(str(v['estado'])+' | investigação encerrada')
                    if v['estado']!='pausado':bar.stop();bar.configure(mode='determinate',maximum=100,value=100)
                    finalizar_evidencia(v['estado'],v)
                    if v['estado']!='pausado' and repositorio() is not None:
                        status.configure(text='Exportando resultados e evidências locais…')
                        p=Path(origem.get()).expanduser()
                        def copiar(p=p,z=v):
                            try:z['exportacao_local']=str(exportar(p))
                            except Exception as e:z['aviso_exportacao']=str(e)
                            q.put(('exportado',z))
                        threading.Thread(target=copiar,daemon=True).start()
                        continue
                elif t=='erro':
                    registrar_status('Erro: '+str(v));finalizar_evidencia('erro')
                st['rodando']=False;bar.stop();pause.configure(state='disabled')
                for b in (start,prep,ent,pick,spin,chk,busca,capturar,deep,exp,destino_btn,ref_btn):b.configure(state='normal')
                if st['fechando']:w.destroy();return
                if t=='preparado':
                    origem.set(v);status.configure(text='Acervo preparado. Iniciando análise…');iniciar();continue
                if t=='erro':status.configure(text='Erro: '+v);messagebox.showerror('ESCRIBA',v+'\n\nLog: '+str(logs()/'investigacao.log'),parent=w)
                else:
                    atualizar_metricas(v)
                    texto=f"{v['estado']} | {v['capturas']} capturas | {v['retomadas']} retomadas | {v['pares_candidatos']} pares candidatos."
                    registrar_status(texto)
                    if v['estado']!='pausado':
                        bar.configure(mode='determinate',maximum=100,value=100)
                        try:
                            if sys.platform=='win32':
                                import winsound
                                winsound.MessageBeep(winsound.MB_ICONASTERISK)
                            else:w.bell()
                        except Exception:w.bell()
                        msg=texto+'\n\nResultados: '+str(Path(origem.get())/SAIDA)
                        if v.get('exportacao_local'):msg+='\nCópia externa: '+v['exportacao_local']+'\nRevise antes de compartilhar.'
                        if v.get('aviso_exportacao'):msg+='\nExportação pendente: '+v['aviso_exportacao']
                        if v.get('aviso_evidencias'):msg+='\nEvidências pendentes: '+v['aviso_evidencias']
                        l=v.get('linguistica',{})
                        if l:
                            msg+='\nLinguística: '+str(l.get('linhas_provisorias',0))+' linhas provisórias | '+str(l.get('retomadas',0))+' etapas reaproveitadas.'
                            for pend in l.get('pendencias',[]):msg+='\n• '+str(pend.get('tarefa',''))+': '+str(pend.get('motivo',''))
                        if v.get('erros'):msg+='\nErros registrados: '+str(len(v['erros']))
                        msg+='\n\nFila automática concluída; hipóteses não são traduções confirmadas.'
                        titulo='Pesquisa linguística encerrada' if st.get('modo')=='linguística' else 'Análise completa encerrada'
                        if v['estado']=='fila_esgotada_com_pendencias':messagebox.showwarning('ESCRIBA — '+titulo+' com pendências',msg,parent=w)
                        else:messagebox.showinfo('ESCRIBA — '+titulo,msg,parent=w)
                    else:
                        bar.configure(mode='determinate',maximum=100,value=0)
                        messagebox.showinfo('ESCRIBA — Pesquisa pausada','Checkpoints preservados. Retome pela mesma pasta.',parent=w)

        except Empty:pass
        if st['rodando']:capturar_evidencia('periodica')
        w.after(150,poll)
    actions=ttk.Frame(footer);actions.pack(fill='x',pady=(2,4))
    start=ttk.Button(actions,text='Iniciar / continuar análise',style='Continuar.TButton',command=iniciar);start.pack(side='left')
    prep=ttk.Button(actions,text='Preparar acervo de fotos/vídeos',command=preparar);prep.pack(side='left',padx=8)
    w.btn_iniciar=start;w.btn_preparar=prep
    pause=ttk.Button(actions,text='Pausar',command=pausar,state='disabled');pause.pack(side='left',padx=8)
    voltar=ttk.Button(actions,text='Voltar ao laboratório' if parent is not None else 'Fechar',command=fechar);voltar.pack(side='right')
    w.btn_voltar=voltar
    extras=ttk.Frame(footer);extras.pack(fill='x',pady=(0,2))
    deep=ttk.Button(extras,text='Continuar pesquisa linguística',command=lambda:iniciar(True));deep.pack(side='left')
    ttk.Button(extras,text='Abrir pasta de resultados',command=abrir_resultados).pack(side='left',padx=6)
    exp=ttk.Button(extras,text='Exportar resultados',command=exportar_resultados);exp.pack(side='left')
    def importar_referencia():
        try:
            if not origem.get().strip():raise ValueError('Selecione o acervo primeiro')
            abrir_importacao(w,Path(origem.get()).expanduser())
        except Exception as e:messagebox.showerror('Referências gráficas',str(e),parent=w)
    ref_btn=ttk.Button(extras,text='Importar referência gráfica',command=importar_referencia);ref_btn.pack(side='right')
    w.btn_exportar=exp;w.btn_aprofundar=deep
    ler_anterior()
    w.protocol('WM_DELETE_WINDOW',fechar)
    w.deiconify();w.lift();w.after_idle(w.focus_set)
    w.after(150,poll);return w

def main():
    parser=argparse.ArgumentParser(description='ESCRIBA — investigação local automática')
    parser.add_argument('--pasta');parser.add_argument('--intervalo',type=float,default=2.);parser.add_argument('--repetir-erros',action='store_true');parser.add_argument('--exaustiva',action='store_true');args=parser.parse_args()
    if args.pasta:
        try:r=executar(args.pasta,args.intervalo,progresso=print,repetir=args.repetir_erros,exaustiva=args.exaustiva);print(json.dumps(r,ensure_ascii=False,indent=2));return 1 if r['erros'] or r['estados_capturas'].get('erro') or r['estados_grafos'].get('erro') else 0
        except KeyboardInterrupt:print('Interrompido. Retome com o mesmo comando.');return 130
    abrir().mainloop();return 0

if __name__=='__main__':sys.exit(main())

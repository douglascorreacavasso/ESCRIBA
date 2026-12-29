"""Contextual, real-control walkthrough for native ESCRIBA workspaces."""
import tkinter as tk
from tkinter import ttk
import unicodedata
def norm(s):
 return ''.join(x for x in unicodedata.normalize('NFKD',str(s).casefold()) if not unicodedata.combining(x))
GUIDES={
'home':[('Abrir biblioteca','Abra o acervo de livros e documentos e escolha como consultar.'),('Criar documento','Entre em Criação e edição para criar, editar, converter ou montar livros.'),('Iniciar digitalização','Abra o fluxo de digitalização e tradução para investigar um manuscrito.')],
'library':[('Buscar no acervo','Pesquise pelo nome e selecione um item real.'),('Leitura paginada','Para livros, escolha leitura paginada ou 3D; os documentos abrem no editor.'),('Abrir','Abra apenas o item selecionado.')],
'creation':[('Criar','Comece com uma folha ou modelo.'),('Editar','Importe um documento para ajustar os campos.'),('Converter','Selecione outro modelo e compare os campos de origem e destino.'),('Montar livro','Crie páginas, capas e configure o livro.')],
'digitize_hub':[('Digitalizar','Escolha o projeto e prepare as páginas.'),('Analisar','Cruze ocorrências, símbolos e dicas do autor.'),('Reconstruir','Use apenas as camadas de página conferidas e mantenha o original.')],
'miningvideo':[('Configurar livro','Defina tipo, tamanho, folhas e numeração. Livro de atas: uma folha tem frente numerada e verso sem número.'),('Capas / extras','Use + Página para acrescentar uma face sem número e Anexar foto para registrar a imagem.'),('Escolher fonte','Importe o vídeo original. Se ele for novo, confira e registre o intervalo sugerido pelo nome.'),('Definir intervalo','Informe primeira/última folha e lado. Conte as faces que realmente consegue ver no vídeo; use 0 se não souber.'),('Extrair automaticamente','Amostre o vídeo selecionado. O carrossel vertical mostra somente os recortes dessa fonte. Recortes não são faces confirmadas.'),('Expandir vídeo','Veja o vídeo em tela ampliada e capture os melhores fotogramas. Confira a nitidez sem identificar automaticamente.'),('Validar páginas deste vídeo','Passe à bancada de validação para identificar a folha e o lado.')],
'miningvideo_validation':[('Ajustar à tela','Confira a página inteira. Use +, roda do mouse e arraste com botão direito para ler símbolos pequenos.'),('Marcar número','Opcional, apenas para a frente numerada. Marque o numeral; a confirmação ensina o leitor.'),('Contorno da página','Marque os limites físicos do papel.'),('Marca-texto símbolo','Marque um símbolo grande, opcionalmente, como exemplo para análise posterior.'),('Nítida','Registre qualidade da captura. Essa decisão não confirma a identidade da página.'),('Ilegível','Retire o recorte da fila ativa sem apagar a fonte. Recapturar mantém a possibilidade de procurar outra imagem.'),('Confirmar + próxima','Preencha a folha e selecione Frente ou Verso, confirme e avance. Uma folha possui dois lados.'),('Estúdio de extração','Volte ao vídeo para reanalisar ou capturar outra imagem se faltar uma face esperada.')],
'01':[('Importar','Selecione ou importe páginas do acervo.'),('Melhoria de imagem','Ajuste a legibilidade da página antes de separar os blocos.')],
'02':[('Contraste','Ajuste contraste e nitidez em uma cópia de trabalho.'),('Salvar','Registre a versão tratada sem apagar a página original.')],
'paper':[('Extrair','Crie a máscara de fundo, preservando a pauta e as tintas separadas.'),('Pincel','Corrija a região com pincel, borracha, laço e amostragem.'),('Salvar','Salve a textura de fundo e continue para grupos.')],
'03':[('Horizontal','Marque as linhas de divisão no manuscrito original.'),('Unir marcados','Agrupe e divida regiões, mantendo a ordem e os limites.'),('Símbolos e traço','Abra um grupo, revise seu corte e avance para o refino.')],
'symbol':[('Caneta Bézier','Ajuste nós da curva sobre o traço real; setas são de edição, não história do manuscrito.'),('Preservar cor da tinta','Separe cor física da tinta e marcação/etiqueta do autor.'),('Aprovar e próximo','Confirme o glifo e passe ao próximo antes de seguir para dicas.')],
'hints':[('Circular','Marque os símbolos relevantes e vincule os elementos por setas.'),('Dica','Registre o contexto que você sabe, sem atribuir tradução sem prova.'),('Cruzar','Compare os vínculos com as ocorrências de outras páginas do mesmo perfil.')],
'profiles':[('Novo perfil','Selecione grupos de páginas com estilos de escrita diferentes.'),('Atribuir páginas','Mantenha cada perfil separado; combine somente por decisão explícita.'),('Iniciar análise automática','Execute o processamento por escopo; os resultados serão candidatos.'),('Abrir revisão humana','Confira as propostas e registre feedback real.')],
'05':[('Símbolos','Explore as ocorrências por forma e posição.'),('Comparar','Compare recortes autênticos, sem tratar associação como significado.')],
'06':[('Sequências','Compare sequências de símbolos e suas recorrências.'),('Cruzar','Use os filtros de escopo e revise as evidências de cada associação.')],
'12':[('Hipótese','Compare abordagens de decifração e suas evidências.'),('Salvar','Registre a hipótese e contradições; não confirme significado sem evidência.')],
'13':[('Alternativa','Revise as interpretações propostas e suas fontes.'),('Confirmar','Confirme apenas com evidência; mantenha desconhecido quando necessário.')],
'14':[('Grafo','Explore conexões de ocorrências registradas.'),('Revisão','Registre o feedback e preserve separação entre hipótese e confirmação.')],
'writing':[('Texto','Preserve o manuscrito e a transcrição literal.'),('Aplicar correção','Confira as propostas ortográficas e de sentido, aceitando apenas quando corretas.'),('Paleta','Preserve desenhos, cores reais e etiquetas separadamente.')],
'book':[('Original','Consulte páginas originais ou reconstruídas conferidas.'),('Próxima','Folheie, ajuste zoom e marque a posição.'),('Livro 3D','Abra o modelo tridimensional para explorar o livro.')],
'reader3d':[('Perspectiva','Altere a posição da câmera e o zoom.'),('Próxima','Folheie ou use o modo automático quando disponível.'),('Leitura paginada','Retorne ao modo de consulta plana.')],
'book3d':[('Formato','Escolha formato de livro e ajuste iluminação e textura.'),('Exportar','Exporte somente quando as camadas necessárias estiverem validadas.')],
'tabs3d':[('Adicionar','Crie uma aba com forma, posição e ângulo próprios.'),('Abertura','Configure abertura, dobradiça e texto sem sobrepor indevidamente as páginas.'),('Salvar','Registre as páginas e o modelo antes de exportar.')],
'15':[('Importar','Selecione o arquivo ou modelo real.'),('Aplicar','Revise as alterações na prévia A4 antes de confirmar.'),('Exportar','Exporte a versão escolhida, preservando arquivos e campos originais.')],
'convert':[('Modelo','Escolha modelo de destino e confira o mapeamento de campos.'),('Converter','Veja a origem e o destino lado a lado.'),('Exportar','Exporte a cópia revisada no formato disponível.')],
'createbook':[('Página','Adicione páginas, texto, imagem e capa.'),('Salvar','Registre as alterações e confira a prévia e as opções de exportação.')],
'16':[('Importar','Selecione documento para extração de estrutura.'),('Analisar','Confira os campos, trechos e hierarquia com indicação de origem.'),('Exportar','Exporte somente a estrutura realmente extraída.')],
'image':[('Importar imagem','Abra imagem original sem modificá-la.'),('Recortar','Selecione a região e ajuste o recorte.'),('Salvar cópia tratada','Salve uma nova cópia e abra a bancada de desenho se precisar.')]
}
class R21Guide:
 def r21_help(self):
  title=getattr(self,'r21_title','Menu principal')
  view=getattr(self,'current_view','');code=getattr(self,'r21_code','')
  key={'home':'home','library':'library','creation':'creation','digitize_hub':'digitize_hub','reader_paginated':'book','reader3d':'reader3d','r21_mining':'miningvideo','image_studio':'image'}.get(view,code)
  if key=='miningvideo' and getattr(self,'r21_media_view',{}).get('work_mode')=='validation':key='miningvideo_validation'
  steps=GUIDES.get(key,[('Menu principal','Escolha o módulo e sua ferramenta contextual.'),('Salvar','Registre as operações disponíveis antes de mudar de área.')])
  app=self.app
  old=getattr(self,'r21_guide_window',None)
  if old is not None and old.winfo_exists():old.destroy()
  w=tk.Toplevel(app);self.r21_guide_window=w;w.title('Como usar — '+title);w.transient(app);w.resizable(False,False)
  w.geometry('490x285+'+str(max(0,app.winfo_rootx()+app.winfo_width()-510))+'+'+str(max(0,app.winfo_rooty()+75)))
  frame=ttk.Frame(w,style='WCard.TFrame',padding=16);frame.pack(fill='both',expand=True)
  ttk.Label(frame,text='GUIA INTERATIVO • '+title,style='WHead.TLabel',wraplength=450).pack(anchor='w')
  step=tk.StringVar();instruction=tk.StringVar();hint=tk.StringVar();idx=[0];marker=[None]
  ttk.Label(frame,textvariable=step,style='WHead.TLabel').pack(anchor='w',pady=(12,4))
  ttk.Label(frame,textvariable=instruction,style='WCard.TLabel',wraplength=445,justify='left').pack(fill='x',pady=6)
  ttk.Label(frame,textvariable=hint,style='WMuted.TLabel',wraplength=445).pack(fill='x',pady=8)
  def remove():
   if marker[0] is not None:
    try:marker[0].destroy()
    except tk.TclError:pass
    marker[0]=None
  def walk(root):
   for child in root.winfo_children():
    if child==w or isinstance(child,tk.Toplevel):continue
    yield child;yield from walk(child)
  def target():
   wanted=norm(steps[idx[0]][0]);options=[]
   for q in walk(app):
    try:
     if not q.winfo_viewable():continue
     text=norm(q.cget('text'))
     if wanted==text or (wanted in text and text):options.append((wanted!=text,q))
    except tk.TclError:continue
   return min(options,key=lambda x:x[0])[1] if options else None
  def highlight():
   remove();q=target()
   if q is None:hint.set('A ferramenta pode estar em um menu ou ainda indisponível nesta etapa.');return
   try:
    q.focus_set();x,y=q.winfo_rootx(),q.winfo_rooty()
    tip=tk.Toplevel(app);marker[0]=tip;tip.overrideredirect(True);tip.attributes('-topmost',True)
    label=tk.Label(tip,text='↓ '+steps[idx[0]][0],bg='#1559df',fg='white',font=('Segoe UI Semibold',10),padx=8,pady=3);label.pack();tip.update_idletasks()
    tip.geometry(f'+{max(0,x)}+{max(0,y-tip.winfo_reqheight()-3)}');hint.set('Controle localizado. A seta indica onde clicar; nada é executado automaticamente.')
   except tk.TclError:remove()
  def refresh():
   remove();label,desc=steps[idx[0]];step.set(f'Passo {idx[0]+1} de {len(steps)} • {label}');instruction.set(desc);hint.set('Use Destacar controle para localizar a ferramenta na tela.')
  def move(d):
   idx[0]=min(len(steps)-1,max(0,idx[0]+d));refresh()
  controls=ttk.Frame(frame,style='WInner.TFrame');controls.pack(side='bottom',fill='x')
  ttk.Button(controls,text='Anterior',command=lambda:move(-1)).pack(side='left')
  ttk.Button(controls,text='Destacar controle',style='WPrimary.TButton',command=highlight).pack(side='left',padx=4)
  ttk.Button(controls,text='Próximo',command=lambda:move(1)).pack(side='left')
  ttk.Button(controls,text='Fechar',command=w.destroy).pack(side='right')
  w.bind('<Destroy>',lambda e:remove() if e.widget==w else None,add='+');refresh()

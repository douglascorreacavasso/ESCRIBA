"""Real source preview, subtle review affordance and page metadata editing."""
import tkinter as tk
from tkinter import ttk,messagebox
from PIL import Image,ImageTk
from .r15_page_metadata import PageMetadata
BG='#f2f5fa';CARD='#ffffff';BLUE='#2a60db';TEXT='#182336';MUTED='#68758b'
class R15Views:
    def page_preview_panel(self,parent,width=250):
        container=ttk.Frame(parent,style='WCard.TFrame',width=width,padding=10);container.pack(side='left',fill='y',padx=(0,10));container.pack_propagate(False)
        ttk.Label(container,text='PRÉVIA DA PÁGINA',style='WHead.TLabel').pack(anchor='w')
        self.page_preview_status=ttk.Label(container,text='Selecione uma página.',style='WMuted.TLabel',wraplength=220);self.page_preview_status.pack(anchor='w',pady=(5,0))
        self.page_preview_canvas=tk.Canvas(container,bg='#e8edf4',height=250,highlightthickness=0);self.page_preview_canvas.pack(fill='both',expand=True,pady=6)
        self.page_preview_canvas.bind('<Configure>',lambda e:self.page_preview_draw())
        self.page_review_button=ttk.Button(container,text='Revisar página selecionada',style='WPrimary.TButton',state='disabled',command=self.review_selected_page);self.page_review_button.pack(fill='x',pady=4)
        self.page_edit_button=ttk.Button(container,text='Editar título / descrição',style='WButton.TButton',state='disabled',command=self.page_edit);self.page_edit_button.pack(fill='x')
        self.page_motion=tk.BooleanVar(value=getattr(self,'r15_motion',True));ttk.Checkbutton(container,text='Realce suave',variable=self.page_motion,command=self.page_motion_changed).pack(anchor='w',pady=4)
        self.page_meta_panel=ttk.Frame(container,style='WInner.TFrame');self.page_meta_panel.pack(fill='x')
        self.page_selected=None;self.page_preview_raw=None;self.page_preview_source=None;self.page_pulse_after=None;self.page_pulse_frames=0;self.page_meta_editing=False
        return container
    def page_motion_changed(self):
        self.r15_motion=bool(self.page_motion.get())
        if not self.r15_motion:self.page_pulse_stop()
    def page_pulse_stop(self):
        if getattr(self,'page_pulse_after',None) is not None:
            try:self.app.after_cancel(self.page_pulse_after)
            except tk.TclError:pass
            self.page_pulse_after=None
        b=getattr(self,'page_review_button',None)
        if b and b.winfo_exists():b.configure(style='WPrimary.TButton')
    def page_pulse(self):
        self.page_pulse_stop();self.page_pulse_frames=0
        if not self.page_motion.get():return
        b=self.page_review_button;s=ttk.Style(self.app)
        # Single, gentle 1.44-second color breathing, not a repeating flash.
        colors=['#2960db','#3067de','#386fe1','#4077e4','#487ee7','#4c82e8','#487ee7','#4077e4','#386fe1','#3067de','#2960db']
        def frame(i=0):
            if not b.winfo_exists() or not self.page_motion.get():return
            s.configure('WReviewPulse.TButton',background=colors[i],foreground='white',padding=(12,8),font=('Segoe UI Semibold',10));b.configure(style='WReviewPulse.TButton');self.page_pulse_frames+=1
            if i<len(colors)-1:self.page_pulse_after=self.app.after(144,lambda:frame(i+1))
            else:self.page_pulse_after=None;b.configure(style='WPrimary.TButton')
        frame()
    def page_preview_select(self,row,pulse=True):
        if self.page_meta_editing and self.page_meta_dirty():
            self.page_preview_status.configure(text='Salve ou cancele os metadados antes de trocar a página.');return False
        self.page_meta_close();self.page_pulse_stop();self.page_preview_raw=None;self.page_preview_source=None;self.page_selected=None
        try:source,im=self.r9_open_image(row)
        except (ValueError,OSError,KeyError) as e:
            self.page_preview_status.configure(text='Origem indisponível.');self.page_review_button.configure(state='disabled');self.page_edit_button.configure(state='disabled');self.page_preview_draw();return False
        self.page_selected=row;self.page_preview_raw=im;self.page_preview_source=source;self.book_index=self.rows.index(row)
        self.page_preview_status.configure(text=row['name']+'\n'+(row.get('description','')[:160] or row['state']))
        self.page_selection_style()
        self.page_review_button.configure(state='normal');self.page_edit_button.configure(state='normal');self.page_preview_draw()
        if pulse:self.page_pulse()
        return True
    def page_selection_style(self):
        for ident,c in getattr(self,'page_card_frames',{}).items():
            if c.winfo_exists():c.configure(style='WSelected.TFrame' if self.page_selected and self.page_selected['id']==ident else 'WCard.TFrame')
    def page_preview_draw(self):
        canvas=getattr(self,'page_preview_canvas',None)
        if canvas is None or not canvas.winfo_exists():return
        canvas.delete('all')
        if self.page_preview_raw is None:return
        im=self.page_preview_raw.copy();im.thumbnail((max(60,canvas.winfo_width()-12),max(80,canvas.winfo_height()-12)))
        self.page_preview_photo=ImageTk.PhotoImage(im);canvas.create_image(canvas.winfo_width()/2,canvas.winfo_height()/2,image=self.page_preview_photo)
    def review_selected_page(self):
        if self.page_selected is None or not self.safe_leave():return
        row=self.page_selected;self.page_pulse_stop();self.review(row)
    def page_meta_dirty(self):
        if not getattr(self,'page_meta_editing',False):return False
        return self.page_title.get()!=self.page_meta_start[0] or self.page_description.get('1.0','end-1c')!=self.page_meta_start[1]
    def page_meta_close(self):
        self.page_meta_editing=False
        for w in self.page_meta_panel.winfo_children():w.destroy()
        if self.page_preview_canvas.winfo_exists():self.page_preview_canvas.configure(height=250)
    def page_edit(self,row=None):
        if self.page_meta_dirty():self.page_preview_status.configure(text='Salve ou cancele o rascunho atual.');return
        if row is not None:
            if not self.page_preview_select(row,pulse=False):return
        if self.page_selected is None:return
        self.page_meta_close();self.page_meta_editing=True;self.page_preview_canvas.configure(height=90)
        row=self.page_selected;self.page_meta_start=(row.get('custom_title',''),row.get('description',''))
        ttk.Label(self.page_meta_panel,text='Título (rótulo de apresentação)',style='WCard.TLabel',wraplength=220).pack(anchor='w')
        self.page_title=ttk.Entry(self.page_meta_panel);self.page_title.pack(fill='x');self.page_title.insert(0,self.page_meta_start[0])
        ttk.Label(self.page_meta_panel,text='Descrição',style='WCard.TLabel').pack(anchor='w',pady=(4,0))
        self.page_description=tk.Text(self.page_meta_panel,height=3,wrap='word',bg='#f5f7fb',fg=TEXT);self.page_description.pack(fill='x');self.page_description.insert('1.0',self.page_meta_start[1])
        self.page_save_meta_button=ttk.Button(self.page_meta_panel,text='Salvar metadados',style='WPrimary.TButton',command=self.page_meta_save);self.page_save_meta_button.pack(fill='x',pady=4)
        actions=ttk.Frame(self.page_meta_panel,style='WInner.TFrame');actions.pack(fill='x')
        ttk.Button(actions,text='Desfazer',style='WButton.TButton',width=10,command=self.page_meta_undo).pack(side='left',fill='x',expand=True,padx=(0,3))
        self.page_cancel_meta_button=ttk.Button(actions,text='Cancelar',style='WButton.TButton',width=10,command=self.page_meta_cancel);self.page_cancel_meta_button.pack(side='left',fill='x',expand=True)
        self.page_title.focus_set()
    def page_meta_cancel(self):
        self.page_meta_close()
    def page_meta_refresh(self):
        row=self.page_selected;self.page_metadata.decorate(self.proj.namespace,row);self.page_meta_close()
        self.page_preview_status.configure(text=row['name']+'\n'+(row.get('description','') or row['state']))
        if self.current_view=='gallery':
            self.gallery_cards()
        elif self.current_view=='mining':
            for table in self.mining_tables.values():
                ix=str(self.rows.index(row))
                if table.exists(ix):values=list(table.item(ix)['values']);values[0]=row['name'];table.item(ix,values=values)
    def page_meta_save(self):
        if not self.page_selected:return
        try:
            self.page_meta_last=self.page_metadata.save(self.proj.namespace,self.page_selected,self.page_preview_source,self.page_title.get(),self.page_description.get('1.0','end-1c'));self.page_meta_refresh()
        except (ValueError,OSError) as e:self.page_preview_status.configure(text=str(e))
    def page_meta_undo(self):
        if self.page_meta_dirty():self.page_preview_status.configure(text='Cancele ou salve o rascunho antes de desfazer.');return
        try:self.page_meta_last=self.page_metadata.undo(self.proj.namespace,self.page_selected,self.page_preview_source);self.page_meta_refresh()
        except (ValueError,OSError) as e:self.page_preview_status.configure(text=str(e))

"""Dicionário experimental local. Nenhuma tradução é inferida automaticamente."""
import sqlite3, json, math, time
from contextlib import closing
from collections import defaultdict
from .gramatica import palavras
from .memoria import digest

class Dicionario:
    def __init__(self, lab, livro):
        lab.livro(livro)
        self.lab, self.livro = lab, livro
        self.path = lab.base/livro/'dicionario.sqlite'
        with closing(self.con()) as c,c:
            c.execute("""CREATE TABLE IF NOT EXISTS registros(
            id INTEGER PRIMARY KEY, seq TEXT NOT NULL, significado TEXT NOT NULL,
            fonte TEXT NOT NULL, peso REAL NOT NULL, estado TEXT NOT NULL,
            assinatura TEXT NOT NULL, hora REAL NOT NULL)""")
    def con(self):
        return sqlite3.connect(self.path, timeout=10)
    def assinatura(self, seq, grupos=None):
        if grupos is None: grupos=self.lab.livro(self.livro)['grupos']
        if not seq or any(g not in grupos for g in seq):
            raise ValueError('Sequência contém grupo inexistente')
        return digest([[g,sorted(grupos[g]['membros'])] for g in seq])
    def registrar(self, seq, significado, fonte, peso=.2, estado='experimental'):
        seq=tuple(seq)
        if not significado.strip() or not fonte.strip() or not math.isfinite(peso) or not 0<=peso<=1 or estado not in ('experimental','validado_usuario','refutado'):
            raise ValueError('Registro inválido')
        sig=self.assinatura(seq)
        with closing(self.con()) as c,c:
            return c.execute('INSERT INTO registros(seq,significado,fonte,peso,estado,assinatura,hora) VALUES(?,?,?,?,?,?,?)',(json.dumps(seq),significado.strip(),fonte.strip(),peso,estado,sig,time.time())).lastrowid
    def historico(self):
        with closing(self.con()) as c:
            rows=c.execute('SELECT id,seq,significado,fonte,peso,estado,assinatura,hora FROM registros ORDER BY id').fetchall()
        out=[]
        grupos=self.lab.livro(self.livro)['grupos']
        cache={}
        for i,s,m,f,p,e,a,h in rows:
            seq=tuple(json.loads(s))
            if seq not in cache:
                try: cache[seq]=self.assinatura(seq, grupos)
                except ValueError: cache[seq]=None
            atual=cache[seq]==a
            out.append(dict(id=i,grupos=list(seq),significado=m,fonte=f,peso=p,estado=e,atual=atual,hora=h))
        return out
    def indice(self):
        # Latest event for a meaning; old entries remain auditable.
        idx=defaultdict(dict)
        for r in self.historico():
            idx[tuple(r['grupos'])][r['significado'].casefold()]=r
        return idx
    def traduzir(self,pagina):
        if pagina not in self.lab.paginas(self.livro): raise ValueError('Página inexistente')
        idx=self.indice(); items=[]; texto=[]; anterior=None
        for p,pos,seq,ids in palavras(self.lab,self.livro,pagina=pagina):
            if p!=pagina: continue
            regs=list(idx.get(seq,{}).values()) if None not in seq else []
            ativos=[r for r in regs if r['atual'] and r['estado']!='refutado']
            confirmados=[r for r in ativos if r['estado']=='validado_usuario']
            estado='desconhecido'; trecho='□'
            if len(confirmados)==1 and len(ativos)==1:
                estado='validado_usuario'; trecho=confirmados[0]['significado']
            elif len(ativos)>1: estado='ambiguo'
            elif ativos: estado='experimental'
            elif any(not r['atual'] for r in regs): estado='revisar_grupo'
            if anterior is not None: texto.append('\n' if anterior[:2]!=pos[:2] else ' ')
            texto.append(trecho); anterior=pos
            items.append(dict(grupos=list(seq),simbolos=list(ids),posicao=list(pos),estado=estado,candidatos=ativos))
        return dict(pagina=pagina,texto=''.join(texto),unidades=items,total=len(items),validadas=sum(i['estado']=='validado_usuario' for i in items),nota='A validação humana não constitui comprovação linguística independente. Hipóteses não são inseridas na tradução.')

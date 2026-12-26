"""Versioned project/page presentation metadata. Original identifiers and bytes are immutable."""
from pathlib import Path
import uuid
from .projeto_revisao import key,digest
from .r13_project import read,write_new,now
class PageMetadata:
    def __init__(self,root):self.root=Path(root)/'PAGINAS_R15'
    def folder(self,namespace,page):return self.root/key(namespace)/key(page)
    def revisions(self,namespace,page,sha):
        rows=[]
        for f in self.folder(namespace,page).glob('*.json'):
            try:r=read(f,{})
            except (ValueError,OSError):continue
            if r.get('namespace')==namespace and r.get('page_id')==page and r.get('source_sha256')==sha:rows.append(r)
        return sorted(rows,key=lambda r:(r['at'],r['id']))
    def current(self,namespace,row):
        r=self.revisions(namespace,row['id'],row.get('sha',''))
        return r[-1] if r else None
    def decorate(self,namespace,row):
        row.setdefault('original_name',row['name'])
        current=self.current(namespace,row);row['custom_title']=current['title'] if current else '';row['description']=current['description'] if current else ''
        row['name']=(row['custom_title']+' • '+row['original_name']) if row['custom_title'] else row['original_name']
        return row
    def save(self,namespace,row,source,title,description,kind='edit',revert_of=None):
        if source['sha']!=row.get('sha') or digest(source['path'])!=source['sha']:raise ValueError('Origem alterada; recarregue a página.')
        title=title.strip();description=description.strip()
        if len(title)>240 or len(description)>4000:raise ValueError('Título máximo 240 caracteres; descrição máxima 4000.')
        event={'id':uuid.uuid4().hex,'at':now(),'namespace':namespace,'page_id':row['id'],'source_sha256':source['sha'],'original_name':row.get('original_name',row['name']),'title':title,'description':description,'kind':kind,'revert_of':revert_of}
        write_new(self.folder(namespace,row['id'])/(event['id']+'.json'),event);return event
    def undo(self,namespace,row,source):
        rows=self.revisions(namespace,row['id'],source['sha'])
        if not rows:raise ValueError('Nenhuma revisão disponível.')
        previous=rows[-2] if len(rows)>1 else {'title':'','description':''}
        return self.save(namespace,row,source,previous['title'],previous['description'],'undo',rows[-1]['id'])

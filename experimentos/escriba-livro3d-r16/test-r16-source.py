"""Static exact-source contract only; no CSS rendering or repeated R15 tests."""
import json,hashlib,re
from pathlib import Path
from html.parser import HTMLParser
r=Path(__file__).resolve().parent
H=lambda b:hashlib.sha256(b).hexdigest()
pins=json.loads((r/'original-pins.json').read_bytes())
lock=json.loads((r/'prereg-lock.json').read_bytes())
for n,h in lock.items():assert H((r/n).read_bytes())==h
orig=r/'original';can=r/'candidate'
checks={}
checks['all_11_original_source_pins']=len(pins)==11 and all(H((orig/n).read_bytes())==m['sha256'] and hashlib.sha1(f'blob {len((b:=(orig/n).read_bytes()))}\0'.encode()+b).hexdigest()==m['git_blob'] for n,m in pins.items())
checks['all_11_files_retained']=set(x.name for x in orig.iterdir())==set(x.name for x in can.iterdir())==set(pins)
checks['only_css_html_changed']={n for n in pins if (orig/n).read_bytes()!=(can/n).read_bytes()}=={'livro3d.css','livro3d.html'}
append=(r/'append-r16.css').read_bytes()
checks['css_exact_append']=(can/'livro3d.css').read_bytes()==(orig/'livro3d.css').read_bytes()+append
old=b'<div id="geometry"></div>'
new='<div id="geometry" tabindex="0" role="region" aria-label="Diagnóstico da geometria (pose e espessura virtual)"></div>'.encode()
checks['html_exact_attribute_only']=(orig/'livro3d.html').read_bytes().count(old)==1 and (can/'livro3d.html').read_bytes().replace(new,old)==(orig/'livro3d.html').read_bytes()
s=append.decode()
def decl(selector):
 m=re.search(re.escape(selector)+r'\{([^{}]+)\}',s)
 return dict(x.split(':',1)for x in m.group(1).split(';')if x)
g=decl('#geometry');c=decl('.center')
checks['natural_note_flow']=g=={'min-width':'0','max-width':'100%','box-sizing':'border-box','min-height':'0','max-height':'none','overflow':'visible','overflow-wrap':'anywhere','white-space':'normal','flex':'0 0 auto'}
checks['scroll_fallback_both_axes']=c=={'min-height':'0','overflow':'auto','overscroll-behavior-y':'contain'} and '@media(min-width:1100px) and (min-height:700px)' in s
checks['no_typography_stage_or_mask_override']=not any(x in s for x in ['font-size','font-family','#stage','overflow:hidden','overflow-x:hidden','visibility:hidden','display:none','line-clamp','text-overflow'])
checks['focus_ring']=decl('#geometry:focus-visible')=={'outline':'2px solid #1a6bdd','outline-offset':'2px'}
class Tag(HTMLParser):
 def __init__(self):super().__init__();self.geom=[];self.checkboxes=[]
 def handle_starttag(self,tag,attrs):
  attrs=dict(attrs)
  if attrs.get('id')=='geometry':self.geom.append((tag,attrs))
  if attrs.get('id')=='thick-enable':self.checkboxes.append((tag,attrs))
p=Tag();p.feed((can/'livro3d.html').read_text())
checks['named_keyboard_region']=p.geom==[('div',{'id':'geometry','tabindex':'0','role':'region','aria-label':'Diagnóstico da geometria (pose e espessura virtual)'})]
checks['default_off_retained']=len(p.checkboxes)==1 and p.checkboxes[0][0]=='input' and p.checkboxes[0][1].get('type')=='checkbox' and 'checked'not in p.checkboxes[0][1]
checks['original_stage_font_and_app_inherited']=b'max-height:46px;overflow-y:auto;font-size:11px' in (orig/'livro3d.css').read_bytes() and b'#stage{height:clamp(345px,44vh,430px)}' in (orig/'livro3d.css').read_bytes() and all(H((can/n).read_bytes())==pins[n]['sha256'] for n in pins if n not in {'livro3d.css','livro3d.html'})
proof={'schema':'escriba.r16.source-contract/1','checks':checks,'passed':sum(checks.values()),'total':len(checks),'changed_sha256':{n:H((can/n).read_bytes())for n in ['livro3d.css','livro3d.html']},'prereg_lock_sha256':H((r/'prereg-lock.json').read_bytes()),'decision':'source_contract_pass'if all(checks.values())else'source_contract_fail','visual':'pending actual browser gate, R15 visual HOLD remains','scope':'static source structural contract only, no rendering, no old suite replay, no HTR or manuscripts'}
with (r/'proof-r16-source.json').open('x',encoding='utf8')as f:json.dump(proof,f,indent=2);f.write('\n')
print(json.dumps(proof))
assert all(checks.values())

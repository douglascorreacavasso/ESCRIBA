"""Independent parser proof, using already installed external readers in base Python."""
from pathlib import Path
from pypdf import PdfReader
from docx import Document
import json,sys
q=Path(sys.argv[1])
p=PdfReader(q/'document.pdf');text='\n'.join(x.extract_text() or '' for x in p.pages)
d=Document(q/'document.docx');dt='\n'.join(x.text for x in d.paragraphs)
checks={'pdf-parser':len(p.pages)==1 and 'Relatório sintético de QA' in text and 'coração' in text,'docx-parser':'Relatório sintético de QA' in dt and 'precisão' in dt,'docx-margins':round(d.sections[0].left_margin.pt)==60}
assert all(checks.values()),checks
(q/'independent.json').write_text(json.dumps(checks),encoding='utf8')
print(json.dumps(checks))

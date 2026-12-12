"""Planejador offline com modelo incorporado ou instalação local personalizada."""
import json,subprocess,os,time,sys,re
from pathlib import Path
from .runtime_paths import raiz_usuario

ACOES=('frequencias','estrutura','contextos','gramatica','segmentacao','validacao')
def incorporado():
    return Path(sys.executable).resolve().parent/'IA_LOCAL' if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]/'dist'/'ESCRIBA'/'IA_LOCAL'

def opcoes(pasta=None):
    """Escolhe pares completos de runtime/modelo; mantém modelos personalizados."""
    local=raiz_usuario()/'IA_LOCAL'
    cfg=local/'config.json'
    modo='auto';ngl=99
    try:
        if cfg.is_file():
            d=json.loads(cfg.read_text(encoding='utf8'))
            modo=d.get('modo','auto');ngl=max(0,min(99,int(d.get('gpu_layers',99))))
    except (OSError,ValueError,TypeError,AttributeError):pass
    if modo=='desativado':return []
    if modo not in ('auto','cpu','gpu'):modo='auto'
    ext='.exe' if os.name=='nt' else ''
    rows=[]
    for base in ([Path(pasta)] if pasta is not None else [local,incorporado()]):
        modelo=base/'modelo.gguf'
        if not modelo.is_file():continue
        for backend in ('vulkan','cpu','runtime'):
            if backend=='vulkan' and (modo=='cpu' or ngl==0):continue
            folder=base/('runtime' if backend=='runtime' else 'runtime/'+backend)
            exe=next((folder/(n+ext) for n in ('llama-completion','llama-cli') if (folder/(n+ext)).is_file()),None)
            if exe is None:continue
            layers=ngl if backend=='vulkan' or (backend=='runtime' and modo!='cpu') else 0
            rows.append((exe,modelo,layers,backend))
            if backend=='runtime' and layers:rows.append((exe,modelo,0,'runtime_cpu'))
    return rows

def inferir(exe,modelo,layers,disponiveis,metricas,cancelar=lambda:False):
    """Instruções limitadas: só aceita identificadores da fila, nunca código."""
    prompt=('You schedule linguistic tests. Pick exactly one available task. '
            'Do not translate or invent meanings. Available: '+json.dumps(disponiveis)+
            '. Metrics: '+json.dumps(metricas,ensure_ascii=True)[:2000])
    # Template explícito para Qwen; modelos personalizados ainda recebem a lista limitada.
    prompt='<|im_start|>system\nYou are a research scheduler.<|im_end|>\n<|im_start|>user\n'+prompt+'<|im_end|>\n<|im_start|>assistant\n'
    grammar='root ::= '+' | '.join(json.dumps(a) for a in disponiveis)
    cmd=[str(exe),'-m',str(modelo),'-p',prompt,'--no-conversation','--no-display-prompt','--simple-io','--color','off','--grammar',grammar,'-n','32','-c','2048','--temp','0','-ngl',str(layers),'-t',str(min(4,max(1,os.cpu_count() or 2)))]
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('LLAMA_ARG_','LLAMA_SERVER_','GGML_BACKEND_PATH'))}
    inicio=time.monotonic()
    try:
        with subprocess.Popen(cmd,cwd=str(exe.parent),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8',errors='replace',env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as p:
            while True:
                try:out,err=p.communicate(timeout=.5);break
                except subprocess.TimeoutExpired:
                    if cancelar() or time.monotonic()-inicio>90:
                        p.kill();p.communicate()
                        return None,dict(estado='cancelado' if cancelar() else 'timeout')
            a=re.sub(r'\s*\[end of text\]\s*
            if p.returncode==0 and a in disponiveis and not cancelar():
                m=re.search(r'offloaded\s+(\d+)\s*/\s*(\d+)\s+layers',err,re.I)
                return a,dict(estado='ia_local',acao=a,gpu_layers_solicitadas=layers,gpu_layers_reportadas=int(m[1]) if m else None,segundos=round(time.monotonic()-inicio,3))
            return None,dict(estado='resposta_invalida',codigo=p.returncode,diagnostico=err[-600:])
    except (OSError,ValueError) as e:return None,dict(estado='runtime_indisponivel',motivo=str(e))

def escolher(pendentes,metricas,cancelar=lambda:False):
    disponiveis=[a for a in pendentes if a in ACOES]
    if not disponiveis:return None,{'estado':'sem_tarefas'}
    tentativas=[]
    for exe,modelo,layers,backend in opcoes():
        if cancelar():break
        a,d=inferir(exe,modelo,layers,disponiveis,metricas,cancelar)
        d['backend']=backend;tentativas.append(d)
        if a in disponiveis:return a,dict(d,tentativas=tentativas)
    return disponiveis[0],{'estado':'motor_deterministico','motivo':'IA desativada, ausente ou sem resposta elegível','tentativas':tentativas}
, '', out).strip()
            if p.returncode==0 and a in disponiveis and not cancelar():
                return a,dict(estado='ia_local',acao=a,gpu_layers_solicitadas=layers,segundos=round(time.monotonic()-inicio,3))
            return None,dict(estado='resposta_invalida',codigo=p.returncode,diagnostico=err[-600:])
    except (OSError,ValueError) as e:return None,dict(estado='runtime_indisponivel',motivo=str(e))

def escolher(pendentes,metricas,cancelar=lambda:False):
    disponiveis=[a for a in pendentes if a in ACOES]
    if not disponiveis:return None,{'estado':'sem_tarefas'}
    tentativas=[]
    for exe,modelo,layers,backend in opcoes():
        if cancelar():break
        a,d=inferir(exe,modelo,layers,disponiveis,metricas,cancelar)
        d['backend']=backend;tentativas.append(d)
        if a in disponiveis:return a,dict(d,tentativas=tentativas)
    return disponiveis[0],{'estado':'motor_deterministico','motivo':'IA desativada, ausente ou sem resposta elegível','tentativas':tentativas}


def autoteste(destino):
    """Exige resposta de um modelo real do pacote CPU. Não aceita fallback."""
    p=incorporado()
    exe=p/'runtime'/'cpu'/('llama-completion.exe' if os.name=='nt' else 'llama-completion')
    modelo=p/'modelo.gguf'
    if not exe.is_file() or not modelo.is_file():raise ValueError('IA incorporada ausente')
    a,r=inferir(exe,modelo,0,['frequencias','estrutura'],{'linhas':100,'componentes':550,'concluidas':[]})
    result=dict(r,backend='cpu',modelo_bytes=modelo.stat().st_size,teste='inferencia_real',acao_aceita=a in ('frequencias','estrutura'))
    Path(destino).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    if not result['acao_aceita'] or r['estado']!='ia_local':raise RuntimeError('Inferência CPU não homologada: '+str(r))
    return result

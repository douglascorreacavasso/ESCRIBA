"""Planejador opcional offline. A saída do modelo nunca é executada como código."""
import json,subprocess,os,time
from pathlib import Path
from .runtime_paths import raiz_usuario

ACOES=('frequencias','estrutura','contextos','validacao')
def escolher(pendentes,metricas,cancelar=lambda:False):
    disponiveis=[a for a in pendentes if a in ACOES]
    if not disponiveis:return None,{'estado':'sem_tarefas'}
    pasta=raiz_usuario()/'IA_LOCAL'
    exe=pasta/'runtime'/('llama-cli.exe' if os.name=='nt' else 'llama-cli')
    modelo=pasta/'modelo.gguf'
    if not exe.is_file() or not modelo.is_file():return disponiveis[0],{'estado':'motor_deterministico','motivo':'runtime/modelo local opcional ausente'}
    # Apenas métricas agregadas, sem documentos, credenciais, ferramentas ou rede.
    prompt=('Voce e um planejador de testes linguisticos. Escolha somente um codigo da lista. '
            'Nao invente traducoes. Responda somente o codigo. Lista: '+json.dumps(disponiveis)+
            '. Metricas: '+json.dumps(metricas,ensure_ascii=True)[:2000])
    grammar='root ::= '+' | '.join(json.dumps(a) for a in disponiveis)
    # GPU apenas se configurada; falha de backend volta para CPU.
    cfg=pasta/'config.json';ngl=0
    try:
        if cfg.is_file():ngl=max(0,min(99,int(json.loads(cfg.read_text(encoding='utf8')).get('gpu_layers',0))))
    except (ValueError,OSError,TypeError):pass
    for layers in dict.fromkeys([ngl,0]):
        if cancelar():break
        cmd=[str(exe),'-m',str(modelo),'-p',prompt,'--no-conversation','--no-display-prompt','--grammar',grammar,'-n','32','-c','2048','--temp','0','-ngl',str(layers)]
        try:
            with subprocess.Popen(cmd,cwd=str(exe.parent),stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8',errors='replace',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as p:
                inicio=time.monotonic()
                while True:
                    try:out,_=p.communicate(timeout=.5);break
                    except subprocess.TimeoutExpired:
                        if cancelar() or time.monotonic()-inicio>90:p.kill();p.communicate();break
                else:out=''
                if p.returncode==0 and not cancelar():
                    a=out.strip()
                    if a in disponiveis:return a,{'estado':'ia_local','gpu_layers_solicitadas':layers,'acao':a}
        except (OSError,ValueError,UnboundLocalError):pass
    return disponiveis[0],{'estado':'motor_deterministico','motivo':'modelo indisponivel, timeout ou resposta invalida'}

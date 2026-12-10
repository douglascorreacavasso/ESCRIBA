import sys,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.decifracao import decifrar
ref=("a casa tem uma porta e uma janela\na porta da casa esta aberta\na janela da casa esta fechada\n")*30
from escriba.lingua import texto_linhas
ls=texto_linhas(ref)[:15]
keys={c:"G"+str(i) for i,c in enumerate(sorted(set("".join("".join(l) for l in ls))))}
enc=[[keys[c] for c in l] for l in ls]
pistas={v:k for k,v in keys.items()}
r=decifrar(enc,ref,pistas,100)
assert r["mapa"]==pistas and not r["confirmado"] and r["p"]<.01
r2=decifrar(enc,ref,{},1000)
assert len(set(r2["mapa"].values()))==len(keys)
assert r2==decifrar(enc,ref,{},1000)
try:decifrar([["x"]],ref)
except ValueError:pass
else:raise AssertionError("amostra insuficiente aceita")
print("M4A OK",r["p"],r2["p"],sum(r2["mapa"][v]==k for k,v in keys.items()),len(keys))

import time
from concentracion.sistema import programas as p
exes=("svchost.exe","explorer.exe","lsass.exe")
def foto(): return {(e,i) for e in exes for i in p._procesos({e})}
a=foto(); print("al empezar", {e:sum(x[0]==e for x in a) for e in exes}, "explorer", [i for e,i in a if e=="explorer.exe"], flush=True)
t=time.time()
while time.time()-t<75:
    time.sleep(1); b=foto()
    if a-b: print(f"{time.time()-t:.0f} s: desaparecen solos", sorted(a-b), flush=True)
    if b-a: print(f"{time.time()-t:.0f} s: aparecen", sorted(b-a), flush=True)
    a=b

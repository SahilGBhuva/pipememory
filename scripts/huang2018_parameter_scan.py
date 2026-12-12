import sys, itertools, numpy as np
sys.path.insert(0, ".")
import importlib.util
spec = importlib.util.spec_from_file_location("h", "scripts/independent_huang2018.py"); h = importlib.util.module_from_spec(spec); spec.loader.exec_module(h)
df = h.load()
for pipe in ("HDPE","PEX-B"):
    s = df[(df.condition=="0.05pct")&(df["pipe"]==pipe)].set_index("day"); idc=float(s.id_cm.iloc[0])
    best=[]
    for D,K,w in itertools.product(np.exp(np.linspace(np.log(1e-10),np.log(1e-7),25)), (2,5,10,24,50,100), (0.05,0.1,0.2,0.3)):
        f=h.forward(idc,D,K,w,935.0)
        days=[0,3,6,9,15,30]; r=np.log([f[d]/s.loc[d,"benzene_ug_L"] for d in days])
        rel=r[1:]
        best.append((np.sqrt(np.mean(r**2)), np.sqrt(np.mean(rel**2)), D,K,w, [round(f[d],2) for d in days]))
    best.sort(key=lambda x:x[0])
    for b in best[:3]: print(pipe, "rms all %.2f rel %.2f D %.2e K %g wall %g"%b[:5], b[5])
    # scale-free shape fit: allow C0 free (log-shift) on release days only
    sh=[]
    for D,K,w in itertools.product(np.exp(np.linspace(np.log(1e-10),np.log(1e-7),25)), (24,), (0.1,0.2,0.3)):
        f=h.forward(idc,D,K,w,1.0); days=[3,6,9,15,30]
        r=np.log([f[d] for d in days])-np.log([s.loc[d,"benzene_ug_L"] for d in days]); r-=r.mean()
        sh.append((np.sqrt(np.mean(r**2)),D,w))
    sh.sort(); print(pipe,"shape-only best (C0 free, K24): rms %.2f D %.2e wall %g"%sh[0])

import sys; sys.path.insert(0, ".")
import importlib.util
spec = importlib.util.spec_from_file_location("h", "scripts/independent_huang2018.py"); h = importlib.util.module_from_spec(spec); spec.loader.exec_module(h)
from src.inference.ensemble import Prior, build_ensemble, lab_chain_tests, update, SOAK
from src.physics.pipe_wall import PipeGeometry
df = h.load(); tests = lab_chain_tests(h.FULL); by = {h.FULL[i+1]: t for i, t in enumerate(tests)}
for pipe in ("HDPE", "PEX-B"):
    s = df[(df.condition=="0.05pct")&(df["pipe"]==pipe)].set_index("day")
    ens = build_ensemble(PipeGeometry(float(s.id_cm.iloc[0])/2, 0.3), Prior(exposure_mode="batch"), n_phys=300, n_conc=90, seed=0)
    for cal in ([3,6,9], [3,6,9,15], [3,6,9,15,30]):
        d = update(ens, [(by[x], float(s.loc[x,"benzene_ug_L"]), h.DL) for x in cal], h.SIGMA)
        print(pipe, cal, "mismatch", d.mismatch, "chi2 %.1f thr %.1f ess %.0f" % (d.best_chi2, d.chi2_threshold, d.ess))
    d = update(ens, [(SOAK, 214.0 if pipe=="HDPE" else 269.0, h.DL)] + [(by[x], float(s.loc[x,"benzene_ug_L"]), h.DL) for x in (3,6)], h.SIGMA)
    print(pipe, "soak+3,6 mismatch", d.mismatch, "chi2 %.1f thr %.1f" % (d.best_chi2, d.chi2_threshold))

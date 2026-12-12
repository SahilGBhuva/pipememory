# PROGRESS (updated 2026-12-12)

## Completed
- **Repo:** created at `/Users/Sahil/code/pipememory` (moved from a temporary session folder with Git history preserved). First commit: 12ff185.
- **EPA dataset:** `bz_pipe_data.xlsx` downloaded (public domain) and inspected. It has sheets Fig1, Fig2a–d, Fig3a–b and Fig4.
- **Research reports:**
  - `research/paper_parameters.md`: equations, boundary conditions, Table 1, protocol, sheet mapping, licenses.
  - `research/field_context_and_protocols.md`: MCLs, stagnation protocols, field concentrations.
  - `research/competitor_matrix.md`: capability matrix and gap analysis.
- **Physics solver:** `src/physics/pipe_wall.py`. Finite-volume discretization with exact matrix-exponential time stepping, the paper's outer-sink boundary, batch soak, and an exact mass ledger.

## Tests executed (real results)
- `.venv/bin/python -m pytest -q`: **78 passed** (physics only).
- **Code check against the paper's published model curves** (our solver, ASTM SIDR inside diameters, the paper's D and K):
  - Fig2a, Fig2b and Fig2d match to about 1% RMS log error.
  - Fig2c (PEX) is off by about 8%.
  - CORRECTED: Wall thickness matters below ~0.3 cm: nominal SIDR-11.5 walls (0.137 cm 1/2", 0.182 cm 3/4") under-predict late days (Fig2b RMS log 0.35). Results stop changing once the wall reaches ~0.25-0.3 cm; validation uses an INFERRED 0.4 cm wall (reproduces published model to RMS log 0.003-0.02 for all Fig2-4 curves). PEX ID inferred 0.495 in. Fig3/4 imply a hidden day-8 changeout. Measurement+model log-residual SD from Fig1 = 0.142 (use sigma ~0.15). See results/epa_validation.md.

## Blockers / open issues
- **Supporting information unreachable** (bot check / 403). Pipe inner diameter, wall thickness, node count and detection limit are therefore unknown, and geometry is an assumption.
- **PEX inner diameter** needs inferring; Fig2c currently mismatches.
- **Fig1 row order** is not documented. It is inferred to be 30 series.

## Next actions
1. Finish EPA retrospective validation: calibrate on days 0–3, predict held-out later days, check interval coverage (validation work stream).
2. Build `src/inference` (ensemble, censored likelihood, mismatch flag) and `src/optimization` (EIG / expected posterior variance, greedy budget, baselines).
3. Run the synthetic benchmark plus the real-data hold-out benchmark into `results/`.
4. Build the Streamlit app (sections A–I) and the export.
5. Write the README, `submission/` materials and AI disclosure; deploy (free tier); create the public GitHub repo only with user approval.

## Time-sensitive
- Feature freeze: 10:30 PM PT tonight.
- Target submission: Sun 9:15 AM PT. Hard deadline: 10:00 AM PT.
- The demo video (2 minutes or less) is recorded Sunday morning.


## Update (EPA validation complete)
- `scripts/run_epa_validation.py` (~0.5 s, deterministic) -> results/epa_validation.{json,md}.
- Held-out (fit D on days 0-3, K fixed): pooled RMS log error 0.112, median abs rel error 6.1%, 80/95% coverage 0.84/0.98 with Fig1 sigma. Refitting C0 too: RMS 0.182; 1/2" curves fail (C0-D trade-off with only 4 early points) -- reported honestly.
- Fig1: 30 series; paper regression reproduced (slope 1.0297, intercept -0.351, r2 0.9798).
- Test suite: 85 passed.
- Public repo: https://github.com/SahilGBhuva/pipememory
## Next (unowned work streams for parallel sessions)
1. src/validation/benchmark.py: synthetic benchmark of optimizer vs 5 baselines (held-out truths, noise, censoring, model mismatch, out-of-prior truths), results/benchmark.*.
2. tests/test_inference.py, tests/test_design.py.
3. app.py (Streamlit) per CLAUDE.md product design + demo script.
4. submission/ materials, README.md.

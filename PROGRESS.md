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
  - Results are almost insensitive to wall thickness.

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

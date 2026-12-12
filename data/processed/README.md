# data/processed

## epa_fig2_long.csv

Tidy form of sheets Fig2a-Fig2d of `data/raw/bz_pipe_data.xlsx`.

Provenance: US EPA, "Sorption modeling data for benzene in polyethylene pipe",
doi:10.23719/1528322. US public domain (17 U.S.C. 105; EPA ScienceHub license). Companion paper:
Haupert et al. (2023) ACS ES&T Water 3(8):2247-2254, doi:10.1021/acsestwater.3c00040.

Columns:
- sheet: source sheet (Fig2a-d).
- material, size, source, soak_weeks, table1_row: panel identity. This was inferred from the
  paper's Figure 2 panel titles and Table 1 by matching day-0 values. Field pipe size is not given;
  it is marked as an assumed 3/4".
- day: extraction day since the end of the soak. Day 0 is the soak water itself. Each later row is
  sampled at a water changeout.
- c_over_c0_pct_measured: 100*C/C0, experimental (triplicate mean). C0 is the paper's fitted C0.
- c_over_c0_pct_papermodel: 100*C/C0 from the paper's fitted model.

Regenerate with `.venv/bin/python scripts/run_epa_validation.py`.

# PIPEMEMORY

PIPEMEMORY is an open research prototype for benzene in polyethylene water service lines after wildfires.
Polyethylene pipe walls (HDPE, PEX) soak up benzene and release it into water that stands still.
The tool fits possible contamination histories to lab results from one service line.
It forecasts benzene in the first draw after a 72-hour stagnation on a chosen day.
It ranks the next stagnation tests by how much each is expected to narrow that forecast.
It is decision support only. It does not certify water as safe.

All forecasts, histories and plans are simulated model output.
Inputs labelled "your data" or "your measurements" are your entries and are not verified.
The EPA lab mode uses real public laboratory measurements.

## Install and run

You need Python 3.12 and `git`.
The commands below use the virtual-environment path for Linux and macOS.

```bash
git clone https://github.com/SahilGBhuva/pipememory.git
cd pipememory
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m uvicorn app:app --port 8010
```

Open `http://localhost:8010/app` in a browser.

## First answer

The app opens in **EPA lab evidence** mode with real public EPA lab measurements.
On your first visit a welcome panel appears. Click **Explore the EPA example**.
The **Rebound forecast** chart shows the median forecast and its 90% range for the held-out day-27 target.
The model sees the first four measured days only. The later days stay hidden.
Use **Take the guided demo · 7 steps** for a guided tour of the same example.
The landing page is at `http://localhost:8010/`.

## Use your own lab data

Open `http://localhost:8010/app?custom`, or click **Custom investigation** at the top of the app.

1. Choose the pipe material (`HDPE` or `PEX`).
   Both use the same modelled parameter ranges. The choice records the pipe type.
2. Enter the inner radius and wall thickness in cm.
   Accepted range: inner radius 0.3–3.0 cm, wall 0.1–1.0 cm.
   You can prefill these values from a measured EPA lab pipe.
   The app warns when the values are outside the measured EPA pipe range.
3. Enter one row per flush, in time order, or import a CSV.
   **Load an example** fills placeholder rows that are not real data.
4. Set the forecast day, lab budget, decision focus and threshold.
   Forecast day is a whole day from 1 to 365 (default 57).
   Lab budget is 0–10 additional tests (default 3).
5. Tick **I confirm the sampling and flushing history**.
   The analysis will not run until you confirm it.
6. Click **Run analysis**.
   The answer appears in step 2 and the chart, and the plan appears in step 4.

The CSV template is at `http://localhost:8010/api/custom/template.csv`, or use the download link in the app.

```csv
flush_day,stagnation_hours,result,detection_limit,sampled
0,72,12.5,0.5,yes
3,72,ND,0.5,yes
6,24,,,no
```

CSV rules:

- `flush_day` is the flush day. Day 0 is the first flush after contaminated water stopped entering the line.
- `stagnation_hours` is how long the water stood before that flush. It must be more than 0 and at most 720 hours.
- `result` is a number, `ND`, or `<DL` (for example `<0.5`).
- `detection_limit` is the laboratory reporting limit. Every sampled row needs a positive value.
- `sampled` is `yes` or `no`. A row with `sampled=no` still counts as a flush in the history.
- Choose the units in the app (`µg/L` or `mg/L`). The file has no unit column.
  Changing the units selector does not convert the numbers. Check them against the file.
- Non-detects and results below the detection limit are censored below that limit.
  They are never treated as zero or as proof of absence.
- The file can have at most 40 rows and 50 kB.
- At least one row must be sampled.
- Tests must finish by the forecast day. New tests in the plan must finish 3 days before it.
- Enter every flush since day 0, including flushes that were not sampled.
  An omitted flush changes the wall inventory and can hide a model mismatch.

The app sends your entries to the local server only to compute the result. It does not store them.

## What the answer numbers mean

- **Middle forecast (`q50`)** is the median of the model's simulated forecasts.
  Half of the simulated forecasts are below it and half are above it.
- **90% interval (`q05` to `q95`)** is the middle 90% of the simulated forecasts.
  It is a simulated range, not a guarantee that the true value lies inside it.
- **50% interval (`q25` to `q75`)** is the middle 50% of the simulated forecasts.
  The chart draws it as the inner band. The export prints the median and the 90% interval.
- **Coverage** is the simulated share of known true values that fell inside the 90% interval.
  The target is 90%. No setting reaches 90% on every tested case.
- **Exceedance probability** is the modelled chance that the forecast first draw is above your threshold.
  It is a model output, not a compliance determination.
- **Warnings** appear in step 3 Diagnostics.
  **MODEL MISMATCH** means no modelled history fits your measurements. Do not rely on the forecast or plan.
  Other warnings flag edge-of-range inputs, structure issues, low effective sample size and non-detects.
- In Custom investigation, your entries are **your measurements** and are not verified.
  Every history, forecast and plan computed from them is **simulated model output**.

## Switch guide

All five switches are off by default.
All numbers here are simulated model results, not lab or field evidence.
The full guide is at [`results/README.md`](results/README.md).
Final matrix numbers are in [`results/summary_matrix.json`](results/summary_matrix.json) and [`results/summary.md`](results/summary.md).

| What you see in the data | What to turn on | Simulated coverage | What it cannot do |
|---|---|---|---|
| Clean stagnant lab case: wall measured, low noise, results fit well. | Leave all switches off. Tick **Use a larger history ensemble** only for a slightly wider range and longer run time. | Defaults: control 0.88. Larger ensemble: control 0.91. It uses 243,000 histories instead of 27,000 and is about 8 times slower for a forecast-only refit. | No switch can fix a problem the data do not show. All five switches on makes the control 90% range about 50% wider (mean log width 0.354 to 0.534). |
| Tests are back-to-back with no gap (a lab soak or changeout series). | Leave both flow switches off. | The app warns that a flow estimate is not real when tests have no gap. | Flow switches cannot show flow from back-to-back tests. The same data also fit stagnant gaps. Collect a test with an idle gap if flow matters. |
| Wall thickness is not reported, or could be off by more than about 25%. | Get a better wall measurement first. Tick **My wall thickness is uncertain** only if the entered wall is likely within about 25%. | The switch varies the wall from 0.8 to 1.25 times the entered value. It shows three quick answers and their spread in step 3 and the export. Wall study: half wall 0.50 to 0.53, third wall 0.40 to 0.40, 2.5 times wall 0.90 to 0.87, nominal 0.90 to 0.90. It gave no real gain. | It cannot rescue a wall typed far wrong. The inner radius is not varied. |
| Results scatter widely around the fitted model (strong lab noise). | Tick **Estimate the lab noise level from my results**. | It estimates noise from leave-one-out residuals. It needs 3 detected results and never lowers the noise. 2x noise coverage rises from 0.63 to 0.85. Control rises from 0.88 to 0.90. All five changes rise from 0.37 to 0.78. | It still stays below 0.90 on 2x noise and all five changes. A high noise estimate can also mean model mismatch. Get repeat lab tests or more results to tell them apart. |
| Clean-water flow likely between tests (normal use). | Tick **Water may have flowed between tests (normal use)**. | It mixes stagnant gaps, full-gap flow and a partial flowing gap. Flow study: coverage 0.27 to 0.90. With the larger ensemble: 0.38 to 0.91. | It has no flow-rate measurement and does not cover every time pattern. A rising ramp still fails with this switch (0.46). Tick the ramp switch if water use may rise over time. |
| Water use may rise steadily over time (a ramp). | Tick **Flow may ramp up steadily between tests**. | It adds a rising ramp to the flow mixture and replaces the flowing-use switch. Matrix: flow coverage 0.87 with the default ensemble and 0.90 with the larger ensemble. | It cannot cover falling ramps or other flow shapes outside its four cases. It is still a simulated model, not a flow measurement. |
| The outer wall is sealed off from the surroundings. | No switch helps. | All options on gives sealed-wall coverage 0.84. | No switch models a sealed outer wall, and coverage stays below 0.90. Get another lab test or ask an engineer about the outer boundary. |
| Exposure was a one-time batch soak or spill, not constant contaminated water. | No batch switch exists. | All options on gives batch-exposure coverage 0.93 when batch is the only change. | No switch models batch exposure. All five changes together drop to 0.81. If the exposure history matters, get another lab test and treat the range as provisional. |
| All five problems at once (wrong wall, sealed outer wall, batch exposure, flowing use, strong noise). | You can tick all five switches, but they cannot make this case safe. Get another lab test or better wall and pipe data. | All options on gives the highest or tied coverage in every case: control 0.93, wall 0.92, sealed 0.84, batch 0.93, flow 0.90, noise 0.89, all five 0.81. | All five is still 0.81 (19 of 100 truths missed). Do not treat all-on as a guarantee. |
| A model-mismatch warning appears. | No switch helps. Do not rely on the forecast or plan. Get another lab test or check for missed flushes or a pipe outside the model's scope. | Switches change the flow structures, wall range or noise estimate inside the model. They do not remove the model-mismatch warning. | A higher noise estimate does not clear mismatch. All switches on still gives the warning on 11 of 100 all-five cases. |

## Honest limits

- **All coverage numbers are simulated.** The matrix uses one seed and 100 in-prior truths per case.
  These are not field results and not lab validation of your pipe.
- **Scope: benzene in polyethylene only.** The model covers HDPE and PEX-b. PEX-a was not tested by EPA.
  It does not cover copper, PVC or other contaminants.
- **Stagnant-pipe physics.** The EPA physics was validated on stagnant lab pipe at 19–22 °C, not on flowing, heated or fire-damaged pipe.
  The flow switches are opt-in and experimental.
- **Your pipe parameters are priors.** Wall diffusivity and partition coefficient are drawn from EPA lab-pipe ranges.
  They are not measured for your pipe. Wall uncertainty only varies the wall from 0.8 to 1.25 times your entry.
- **The history is not identifiable.** Different exposure histories fit the same lab results.
  The app shows competing histories, not one known truth.
- **No setting reaches 0.90 coverage on every case.**
  Defaults: clean 0.88, flowing use 0.27, 2x noise 0.63, all five changes 0.37.
  Adaptive noise: 2x noise 0.85, all five changes 0.78.
  Flow ramp: 0.87 with the default ensemble, 0.90 with the larger ensemble.
  All options on: 2x noise 0.89, all five changes 0.81.
  All-options intervals are wider: mean log width 0.532–0.826.
- **The tool comes out low in hard cases.**
  Across all 4,200 matrix rows, the median signed error is -4.7% (60.4% of runs are low).
  Clean control: -2.9% (55.8% low).
  Wrong-physics cases: -4.4% to -10.2%.
  All five changes: -10.2% (69.3% low).
  Upper-tail misses outnumber lower-tail misses (17.1% vs 4.5% overall).
  All 19 all-options all-five misses are above their upper 95% bound.
- **The upper 95% bound is not a 95% guarantee.**
  The truth sits under it 82.9% overall and 81.0% on all five with all options on.
  This check is not a calibrated interval. It was not added to the app.
  The default 90% interval and correction factor were not changed.
- **The mismatch warning is imperfect.**
  It still fires on 11 of 100 all-five cases with all options on.
  With adaptive noise on, the mismatch test uses the starting noise level.
  A high noise estimate can mean the model fits badly, not only that the lab is noisy.
- **The plan is not proven best.** In the simulated benchmark it does not beat the best fixed schedule chosen in hindsight.
  Physics that fits EPA lab data does not transfer to an independent crude-oil lab experiment.
- **This is not a safety determination.**
  PIPEMEMORY does not certify water as safe, recommend lifting advisories, or replace required regulatory sampling.
  A non-detect is not proof of absence.

## Tests and checks

```bash
.venv/bin/python -m pytest -q
for f in web/js/*.js; do node --check "$f"; done
```

The full suite takes about 95 seconds.
Last run on 20 December 2026: 327 passed, 2 xfailed, 1 warning.
The JS syntax check passed.

## Reports and sources

- [`results/README.md`](results/README.md): short what-to-turn-on guide.
- [`results/summary.md`](results/summary.md): final summary of all seven cases and six settings.
- [`results/summary_matrix.json`](results/summary_matrix.json): final matrix numbers.
- [`results/bias_study.md`](results/bias_study.md): signed-error bias and upper 95% bound check.
- [`results/all_five_misses.md`](results/all_five_misses.md): split of the 19 all-five misses (noise 11, flowing use 6, sealed outer 2, wall 0, batch 0).
- [`results/noise_case_study.md`](results/noise_case_study.md), [`results/flow_case_study.md`](results/flow_case_study.md), [`results/flow_ramp_study.md`](results/flow_ramp_study.md), [`results/wall_uncertainty_option_0.80-1.25.md`](results/wall_uncertainty_option_0.80-1.25.md), [`results/large_ensemble_option.md`](results/large_ensemble_option.md): option studies.
- [`results/benchmark_v2_analysis.md`](results/benchmark_v2_analysis.md), [`results/epa_validation_audit.md`](results/epa_validation_audit.md), [`results/independent_huang2018.md`](results/independent_huang2018.md): benchmark and validation checks.
- [`submission/limitations_register.md`](submission/limitations_register.md): full limitation register.
- Physics and data: Haupert et al. (2023), ACS ES&T Water, doi:10.1021/acsestwater.3c00040; US EPA sorption dataset, doi:10.23719/1528322.

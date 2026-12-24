# Example and demo data mismatch check

| Case | Mismatch fires | Day | Forecast q50 | q05-q95 |
|---|---:|---:|---:|---|
| Field default observations (Field mode) | False | None | 3.582 ug/L | 2.214-6.262 |
| EPA Fig2a (EPA mode) | False | None | 3.940 mg/L | 1.636-5.584 |
| EPA Fig2b (EPA mode) | False | None | 2.370 mg/L | 1.026-3.513 |
| Field example data (40 rows, Field mode) | False | None | 0.057 ug/L | 0.027-0.288 |
| Custom sample case (4 rows, Custom mode) | False | None | 4.259 ug/L | 3.164-5.500 |
| Custom mode with EPA Fig2b lab data | False | None | 2573.000 ug/L | 2116.000-2876.000 |

## Comparison with stored results and docs

All six cases ran clean: no `Model mismatch` warning fired and `diagnostics.mismatch` was false for every case.
Forecasts match the stored references: EPA Fig2a 1.64-5.58 mg/L, EPA Fig2b 2.37 mg/L,
Field example 0.027-0.288 ug/L, Custom sample 3.16-5.50 ug/L.
No README, walk-through, report or stored result needed wording changes.

## Field default observations (Field mode)
- mismatch fires: False
- firing day: None
- forecast: {'q05': 2.214, 'q50': 3.582, 'q95': 6.262}
- warnings: ['Only 1 detected result(s): with fewer than 3, a wrong model usually cannot be detected yet (an independent lab dataset was flagged only at the 3rd sample). Treat forecasts as provisional and take a further sample to check the model.', 'MODEL LIMIT. No switch adds batch exposure (a one-time spill or soak) or a sealed outer pipe wall. The custom and field model assumes contaminated water stayed at a constant concentration and the outer wall is open to the surroundings.']

## EPA Fig2a (EPA mode)
- mismatch fires: False
- firing day: None
- forecast: {'q05': 1.636, 'q50': 3.94, 'q95': 5.584}
- warnings: ['MODEL LIMIT. No switch adds batch exposure (a one-time spill or soak) or a sealed outer pipe wall. The custom and field model assumes contaminated water stayed at a constant concentration and the outer wall is open to the surroundings.']

## EPA Fig2b (EPA mode)
- mismatch fires: False
- firing day: None
- forecast: {'q05': 1.026, 'q50': 2.37, 'q95': 3.513}
- warnings: ['MODEL LIMIT. No switch adds batch exposure (a one-time spill or soak) or a sealed outer pipe wall. The custom and field model assumes contaminated water stayed at a constant concentration and the outer wall is open to the surroundings.']

## Field example data (40 rows, Field mode)
- mismatch fires: False
- firing day: None
- forecast: {'q05': 0.02665, 'q50': 0.05748, 'q95': 0.2876}
- warnings: ['Only ~6 effective physics scenarios remain; results are coarse.', 'MODEL LIMIT. No switch adds batch exposure (a one-time spill or soak) or a sealed outer pipe wall. The custom and field model assumes contaminated water stayed at a constant concentration and the outer wall is open to the surroundings.']

## Custom sample case (4 rows, Custom mode)
- mismatch fires: False
- firing day: None
- forecast: {'q05': 3.164, 'q50': 4.259, 'q95': 5.5}
- warnings: ['Posterior weight piles up at the upper edge of the D range (46% of weight in the outer 10%); the true history may lie outside the modelled range, and forecasts may be biased.', 'Posterior weight piles up at the upper edge of the T_exp range (60% of weight in the outer 10%); the true history may lie outside the modelled range, and forecasts may be biased.', 'MODEL LIMIT. No switch adds batch exposure (a one-time spill or soak) or a sealed outer pipe wall. The custom and field model assumes contaminated water stayed at a constant concentration and the outer wall is open to the surroundings.']

## Custom mode with EPA Fig2b lab data
- mismatch fires: False
- firing day: None
- forecast: {'q05': 2116.0, 'q50': 2573.0, 'q95': 2876.0}
- warnings: ['NO ROOM FOR NEW TESTS: no candidate test fits between the latest test and the forecast day (a test must finish 3 days before it). Move the forecast day later to get a plan.', 'Posterior weight piles up at the upper edge of the T_exp range (78% of weight in the outer 10%); the true history may lie outside the modelled range, and forecasts may be biased.', 'Posterior weight piles up at the upper edge of the C_exp range (100% of weight in the outer 10%); the true history may lie outside the modelled range, and forecasts may be biased.', 'Only ~8 effective physics scenarios remain; results are coarse.', 'MODEL LIMIT. No switch adds batch exposure (a one-time spill or soak) or a sealed outer pipe wall. The custom and field model assumes contaminated water stayed at a constant concentration and the outer wall is open to the surroundings.']

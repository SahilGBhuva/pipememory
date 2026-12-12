# Narration (227 words)

Record one file per block, named after its id.

### s01  ·  00:00–00:11

**Eleven weeks after California's Camp Fire, one plastic water line still measured twenty-two hundred parts per billion of benzene. The federal limit is five.**

*On screen:* Cold open: real field evidence, typography over dark  
*Evidence:* Draper 2022 (HDPE service line, about 11 weeks after the fire); federal MCL 5 ug/L. research/field_context_and_protocols.md

### s02  ·  00:11–00:18

**Flushing replaces the water, not the wall. Plastic soaks benzene up, then slowly gives it back into clean water.**

*On screen:* 3D: two identical pipes  
*Evidence:* Haupert et al. 2023

### s03  ·  00:18–00:26

**Take two pipes: same plastic, same size. One met strong contamination for a single day. The other, weaker contamination for two months.**

*On screen:* 3D: two different histories fill the walls  
*Evidence:* SIMULATED. video/data/twins.json

### s04  ·  00:27–00:31

**Flush both, wait three days, sample. Same result.**

*On screen:* Flush; identical 50.0 readouts  
*Evidence:* SIMULATED. video/data/twins.json

### s05  ·  00:32–00:45

**Eight weeks on, one is under the limit. The other is four and a half times higher, and over it. This is a simulation, built on EPA's pipe measurements.**

*On screen:* Weeks pass; concentrations diverge  
*Evidence:* SIMULATED, weekly flushing of this 3/4 inch HDPE pipe, day 57. Independently reproduced by the validation stream.

### s06  ·  00:45–00:48

**So what should you measure next?**

*On screen:* Dive into the pipe wall, match cut to the application  
*Evidence:* framing

### s07  ·  00:49–00:59

**This is real EPA lab data. PIPEMEMORY sees only four measurements. Many histories fit them, and each predicts a different rebound.**

*On screen:* App: four measured points, competing histories  
*Evidence:* EPA dataset doi:10.23719/1528322 (Fig2a); live application

### s08  ·  01:00–01:09

**It simulates what each possible next test might report, and picks the one that should narrow the forecast most.**

*On screen:* App: optimizer ranks candidate tests  
*Evidence:* src/optimization/design.py; live application

### s09  ·  01:10–01:21

**Then we reveal that real result. The forecast tightens, the plan changes, and the later measurement still lands inside.**

*On screen:* App: reveal measured day 20, forecast and plan update  
*Evidence:* Retrospective lab replay: 90% interval 1.64-5.58 to 2.97-5.01 mg/L, measured day 27 3.23

### s10  ·  01:23–01:34

**In simulation it beat back-to-back seventy-two hour testing in all twelve setups, but only matched the best simple schedule, and sometimes lost.**

*On screen:* App: benchmark, wins and losses (replaceable)  
*Evidence:* SIMULATED benchmark v2 at 431de04, results/FINDINGS.md section 3: 12 W/0 T/0 L vs back-to-back 72 h; 1/8/3 vs best fixed schedule in hindsight

### s11  ·  01:36–01:46

**A research prototype, checked only against EPA lab data: benzene, polyethylene, still water. It never certifies water safe, or replaces required testing.**

*On screen:* Scope and limits  
*Evidence:* CLAUDE.md section 13

### s12  ·  01:47–01:55

**The wildfire is gone, but the pipes remember. Now we can decide what to ask them.**

*On screen:* 3D pipes, title card  
*Evidence:* project tagline


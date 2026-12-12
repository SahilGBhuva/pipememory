# Narration (209 words)

Record one file per block, named after its id.

### s01  ·  00:00–00:08

**Eleven weeks after California's Camp Fire, one plastic water line still held benzene at twenty-two hundred parts per billion. The limit is five.**

*On screen:* Cold open: real field evidence  
*Evidence:* Draper 2022; federal MCL 5 ug/L

### s02  ·  00:09–00:17

**Take two identical pipes. One met strong contamination for a day. The other, weaker contamination for two months.**

*On screen:* 3D: two identical pipes, different histories  
*Evidence:* SIMULATED. video/data/twins.json

### s03  ·  00:18–00:23

**Flush both, wait three days, sample. Same result.**

*On screen:* Flush; identical first results  
*Evidence:* SIMULATED. video/data/twins.json

### s04  ·  00:24–00:32

**Eight weeks on, one is under the limit. The other is four and a half times higher. This part is simulated.**

*On screen:* Weeks pass; they diverge  
*Evidence:* SIMULATED, weekly flushing, day 57, this 3/4 inch HDPE pipe

### s05  ·  00:35–00:44

**Here is the working tool, on real EPA lab data. We enter a fourth measurement, and it recalculates.**

*On screen:* Software 1: input  
*Evidence:* EPA dataset doi:10.23719/1528322 (Fig2a); live application

### s06  ·  00:45–00:53

**It tests thousands of possible contamination histories. Very different ones still fit these results.**

*On screen:* Software 2: analysis  
*Evidence:* live application: 27,000 histories

### s07  ·  00:54–01:01

**So its forecast for day twenty-seven is a range, not a single number.**

*On screen:* Software 3: forecast  
*Evidence:* live application: 1.64-5.58 mg/L, simulated

### s08  ·  01:02–01:12

**Then it recommends which stored sample the lab should analyse next: the one expected to narrow that range the most.**

*On screen:* Software 4: recommended next measurement  
*Evidence:* src/optimization/design.py; live application

### s09  ·  01:13–01:22

**We reveal that real result. The range tightens, and the recommendation changes from day twenty to day twenty-four.**

*On screen:* Software 5: reveal and update  
*Evidence:* live application

### s10  ·  01:23–01:28

**And day twenty-seven, which the model never saw, falls inside.**

*On screen:* Software 5: check against held-out data  
*Evidence:* EPA measured 3.23 mg/L; forecast 2.97-5.01

### s11  ·  01:29–01:35

**It exports the plan, with its assumptions and limits.**

*On screen:* Software 6: export  
*Evidence:* live application export

### s12  ·  01:35–01:44

**In simulation it beat back-to-back testing in all twelve setups, but only matched the best simple schedule, and sometimes lost.**

*On screen:* Results card  
*Evidence:* SIMULATED benchmark v2, results/FINDINGS.md section 3

### s13  ·  01:44–01:49

**A research prototype. It never certifies water as safe.**

*On screen:* Limits card  
*Evidence:* CLAUDE.md section 13

### s14  ·  01:50–01:56

**The wildfire is gone, but the pipes remember.**

*On screen:* Close  
*Evidence:* project tagline


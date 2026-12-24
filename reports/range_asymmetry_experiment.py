import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import webapp.service as S

F = 1.4
CAP = 5.0


def asymmetric_bounds(median, lo, hi, days_after):
    if days_after <= 0 or hi <= lo or median <= 0:
        return lo, hi
    half = math.log(hi / lo) / 2.0
    low_multiplier = min(1.0 + 2.0 * F * float(days_after), CAP)
    high_multiplier = min(1.0 + F * float(days_after), CAP)
    return (median / math.exp(half * low_multiplier),
            median * math.exp(half * high_multiplier))


count = 0
cap_hits = 0
total = 0
misses = []
for sheet in ("Fig2a", "Fig2b"):
    case = S.epa_case(sheet)
    days = case["days"]
    for hidden in (1, 2, 3, 4):
        observed = days[:-hidden]
        last = max(observed)
        result = S.epa_analyze(sheet, observed_days=observed, budget=0, wide_range=False)
        for row in result["holdout_eval"]["rows"]:
            measured = row["measured"]
            low, high = asymmetric_bounds(row["median"], row["lo90"], row["hi90"],
                                         row["day"] - last)
            total += 1
            if low <= measured <= high:
                count += 1
            if ((1.0 + 2.0 * F * (row["day"] - last)) > CAP or
                    (1.0 + F * (row["day"] - last)) > CAP):
                cap_hits += 1
            if not (low <= measured <= high):
                misses.append((sheet, row["day"], hidden, measured, low, high))

print(f"Inside 95%: {count} of {total}")
print(f"Cap hits: {cap_hits} of {total}")
for sheet, day, hidden, measured, low, high in misses:
    side = "below" if measured < low else "above"
    print(f"Miss: {sheet}, day {day}, {hidden} hidden points, "
          f"measured {measured:g} mg/L, range {low:.2f}-{high:.2f} mg/L, {side}")
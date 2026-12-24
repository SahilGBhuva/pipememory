# Merge decision for PR #14

This note is for someone who has not followed the work.

## What a user will see change

- A `HOW SOLID IS THIS RANGE?` check on Field runs that repeats the file three times and shows forecast ranges.
- A range scorecard in Help, built from real held-out measurements.
- A new `wide_range` setting, off by default, that widens the forecast range for days far from the last measurement.
- When `wide_range` is on and the range hits its widest allowed size, a plain line says so.
- Help now says the wider range is a fit to two real series and can still miss, and that it has a widest limit.

## What stays off by default

- `wide_range` is off by default. With it off, every range and number stays as before.

## What is still not proven

- The wider range is fitted to two real series (Fig2a and Fig2b) and can still miss at the last days of Fig2a.
- A low-side-only widening was tried and did not fix both misses, so it is not used.

## Test result

- Full suite: 650 passed, 2 xfailed, 1 warning (tip 6896873, pushed 2026-12-24T14:28:45Z).
- Doc guards: 10 passed.
- PR #14: mergeable true, state unstable; Vercel preview check success; 139 commits. Main moved and merged cleanly.

## Recommendation

Merge. The branch merges cleanly and the full suite passes; the new wider range is off by default, so default behaviour is unchanged.
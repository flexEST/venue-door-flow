# Venue Door Flow

Replay a ticketed event's arrival counts and staffed lane hours before committing
to a door plan. Each minute shows what arrived, what the lanes could process,
and how much of the queue remains. Use it to compare an early extra lane
against a later opening using the same arrival forecast.

Requires Python 3.9+; no dependencies, venue data uploads, or ticket-level data.

```sh
python3 replay.py examples/concert.json
python3 replay.py --strict examples/concert.json
python3 -m unittest discover -s tests
```

The synthetic concert has a peak queue of 17 people after minute 1. Everyone
gets in before the six-minute horizon, but some wait over the one-minute
target; strict mode returns 1. To compare another staffing plan, copy the
input and move the east lane's opening earlier, then rerun both versions.

## Input and replay rules

- `minutes`: number of minute buckets (1–1440), numbered starting at zero.
- `target_wait`: allowed waiting minutes inclusive. A guest served in their
  arrival bucket waits zero minutes.
- `lanes`: each has a unique `name`, positive integer `per_minute`, and
  `open` intervals as `[start, end)`. Two intervals on the same lane may touch
  but cannot overlap. Capacities from open lanes are pooled.
- `arrivals`: batches of `minute` and positive integer `people`; batches at the
  same minute are summed.

Arrivals join FIFO before each minute's admissions. Unused capacity does not
carry forward. A **bottleneck** minute has people still waiting after all its
capacity was used, including during closures. Served wait metrics exclude
unserved guests; the report separately counts guests already above target
as of the end of the horizon. The peak queue is measured after admissions.
Strict mode returns 1 for any served guest over target or any remaining queue;
invalid input exits 2. Output is JSON and input is never changed.

This is a one-minute planning model for a single shared queue, not a
crowd-safety guarantee or a simulation of separate priority/security lanes.

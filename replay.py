#!/usr/bin/env python3
"""Replay a FIFO admissions queue from aggregate counts."""
import argparse
from collections import deque
import json
from pathlib import Path


def number(value, name, lo=0, hi=10**9):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f"{name} must be an integer in {lo}..{hi}")
    return value


def replay(plan):
    if not isinstance(plan, dict):
        raise ValueError("plan must be an object")
    end = number(plan["minutes"], "minutes", 1, 1440)
    target = number(plan["target_wait"], "target_wait", 0, 1440)
    capacity_delta = [0] * (end + 1)
    lane_names = set()
    for lane in plan["lanes"]:
        name = lane["name"]
        if not isinstance(name, str) or not name.strip() or name in lane_names:
            raise ValueError("lane names must be nonblank and unique")
        lane_names.add(name)
        rate = number(lane["per_minute"], "per_minute", 1)
        previous_end = 0
        for start, stop in sorted(lane["open"]):
            number(start, "interval start", 0, end - 1)
            number(stop, "interval end", start + 1, end)
            if start < previous_end:
                raise ValueError(f"overlapping intervals for {name}")
            capacity_delta[start] += rate
            capacity_delta[stop] -= rate
            previous_end = stop
    arrivals = [0] * end
    for batch in plan["arrivals"]:
        minute = number(batch["minute"], "arrival minute", 0, end - 1)
        arrivals[minute] += number(batch["people"], "people", 1)
    queue = deque()
    capacity = waiting = served = within = total_wait = max_wait = 0
    peak_waiting = peak_minute = 0
    timeline = []
    for minute, arrived in enumerate(arrivals):
        capacity += capacity_delta[minute]
        if arrived:
            queue.append((minute, arrived))
            waiting += arrived
        admitted = min(waiting, capacity)
        remaining = admitted
        while remaining:
            at, size = queue.popleft()
            count = min(remaining, size)
            wait = minute - at
            total_wait += wait * count
            max_wait = max(max_wait, wait)
            if wait <= target:
                within += count
            remaining -= count
            if count < size:
                queue.appendleft((at, size - count))
        waiting -= admitted
        served += admitted
        if waiting > peak_waiting:
            peak_waiting, peak_minute = waiting, minute
        timeline.append({"minute": minute, "arrived": arrived, "capacity": capacity,
                         "admitted": admitted, "waiting": waiting,
                         "bottleneck": waiting > 0})
    overdue_at_end = sum(size for at, size in queue if end - at > target)
    return {"arrived": sum(arrivals), "served": served, "waiting_at_end": waiting,
            "wait_target": target, "served_within_target": within,
            "served_over_target": served - within, "waiting_over_target_at_end": overdue_at_end,
            "served_mean_wait": round(total_wait / served, 3) if served else None,
            "served_max_wait": max_wait if served else None,
            "peak_waiting": peak_waiting, "peak_waiting_minute": peak_minute if peak_waiting else None,
            "capacity_constrained_minutes": sum(t["bottleneck"] for t in timeline),
            "timeline": timeline}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--strict", action="store_true",
                        help="exit 1 if admissions miss the wait target or a queue remains")
    args = parser.parse_args()
    try:
        result = replay(json.loads(args.plan.read_text(encoding="utf-8")))
    except (ValueError, TypeError, KeyError, OSError) as exc:
        parser.exit(2, f"invalid plan: {exc}\n")
    print(json.dumps(result, indent=2))
    return int(args.strict and bool(result["served_over_target"] or result["waiting_at_end"]))


if __name__ == "__main__":
    raise SystemExit(main())

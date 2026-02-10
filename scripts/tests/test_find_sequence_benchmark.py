#!/usr/bin/env python
"""
Benchmark & correctness test for find_sequence() optimization.

Usage:
    python scripts/tests/test_find_sequence_benchmark.py [--save-baseline]

Options:
    --save-baseline   Save current results as baseline JSON for comparison
"""
import sys
import os
import io
import time
import json

# Force UTF-8 output on Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# Setup path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, BASE_DIR)

from volley.sequence_finder import SequenceFinder

DB_PATH = os.path.join(BASE_DIR, 'data', 'volley_fanatics.db')
BASELINE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'baseline_results.json')

# ============================================================
# Test Cases - cover all filter types
# ============================================================
TEST_CASES = [
    {
        "name": "Simple: SERVE → RECEPTION (no filters)",
        "steps": [
            {"action_type": "SERVE"},
            {"action_type": "RECEPTION"}
        ],
        "filters": {}
    },
    {
        "name": "SERVE → RECEPTION → ATTACK (3-step)",
        "steps": [
            {"action_type": "SERVE"},
            {"action_type": "RECEPTION", "team": "opponent"},
            {"action_type": "ATTACK", "team": "same"}
        ],
        "filters": {}
    },
    {
        "name": "SERVE with POINT result",
        "steps": [
            {"action_type": "SERVE", "result": "POINT"}
        ],
        "filters": {}
    },
    {
        "name": "With season filter",
        "steps": [
            {"action_type": "SERVE"},
            {"action_type": "RECEPTION"}
        ],
        "filters": {"season": "2025/2026"}
    },
    {
        "name": "With team filter",
        "steps": [
            {"action_type": "ATTACK", "result": "POINT"}
        ],
        "filters": {"team_name": "Jastrzębski Węgiel"}
    },
    {
        "name": "ATTACK → BLOCK (team opponent)",
        "steps": [
            {"action_type": "ATTACK"},
            {"action_type": "BLOCK", "team": "opponent"}
        ],
        "filters": {}
    },
    {
        "name": "With rally_outcome filter",
        "steps": [
            {"action_type": "SERVE"},
            {"action_type": "RECEPTION", "result": "PERFECT"}
        ],
        "filters": {"rally_outcome": "ATTACK:POINT"}
    },
]


def run_benchmark(finder, test_cases, label=""):
    """Run all test cases, return results dict and total time."""
    results = {}
    total_time = 0.0

    print(f"\n{'='*60}")
    print(f"  BENCHMARK: {label}")
    print(f"{'='*60}")
    print(f"  Events loaded: {len(finder.events)}")
    print(f"  Rotations loaded: {len(finder.rotations)}")
    print()

    for tc in test_cases:
        name = tc["name"]
        steps = tc["steps"]
        filters = tc["filters"]

        # Warm-up (first call may have overhead)
        # Skip warm-up to get honest timing

        # Timed run (average of 3)
        times = []
        match_count = 0
        rally_keys = set()

        for _ in range(3):
            t0 = time.perf_counter()
            matches = finder.find_sequence(steps, filters=filters)
            t1 = time.perf_counter()
            times.append(t1 - t0)
            match_count = len(matches)
            rally_keys = set(m[0] for m in matches)

        avg_time = sum(times) / len(times)
        total_time += avg_time

        results[name] = {
            "count": match_count,
            "rally_keys_hash": hash(frozenset(rally_keys)),
            "avg_time_ms": round(avg_time * 1000, 2),
            "times_ms": [round(t * 1000, 2) for t in times]
        }

        print(f"  {name}")
        print(f"    Count: {match_count:,}  |  Avg: {avg_time*1000:.1f}ms  |  Runs: {[f'{t*1000:.1f}ms' for t in times]}")

    print(f"\n  TOTAL avg time: {total_time*1000:.1f}ms")
    print(f"{'='*60}\n")

    return results, total_time


def compare_results(baseline, current):
    """Compare baseline vs current results for correctness and speed."""
    print(f"\n{'='*60}")
    print(f"  COMPARISON: BEFORE vs AFTER")
    print(f"{'='*60}")

    all_correct = True
    total_speedup = 0
    count = 0

    for name in baseline:
        if name not in current:
            print(f"  ⚠ MISSING test: {name}")
            all_correct = False
            continue

        b = baseline[name]
        c = current[name]

        # Correctness check
        correct = b["count"] == c["count"]
        if not correct:
            all_correct = False

        # Speedup
        speedup = b["avg_time_ms"] / c["avg_time_ms"] if c["avg_time_ms"] > 0 else float('inf')
        total_speedup += speedup
        count += 1

        status = "✅" if correct else "❌"
        print(f"  {status} {name}")
        print(f"     Count: {b['count']} → {c['count']}  |  "
              f"Time: {b['avg_time_ms']:.1f}ms → {c['avg_time_ms']:.1f}ms  |  "
              f"Speedup: {speedup:.2f}x")

    avg_speedup = total_speedup / count if count > 0 else 0
    print(f"\n  Average speedup: {avg_speedup:.2f}x")
    print(f"  All results correct: {'✅ YES' if all_correct else '❌ NO'}")
    print(f"{'='*60}\n")

    return all_correct


def main():
    save_baseline = "--save-baseline" in sys.argv

    if not os.path.exists(DB_PATH):
        print(f"ERROR: Database not found at {DB_PATH}")
        sys.exit(1)

    print(f"Loading SequenceFinder from {DB_PATH}...")
    t0 = time.perf_counter()
    finder = SequenceFinder(DB_PATH)
    load_time = time.perf_counter() - t0
    print(f"Loaded in {load_time:.2f}s ({len(finder.events)} events)")

    label = "BASELINE (BEFORE)" if save_baseline else "CURRENT"
    results, total_time = run_benchmark(finder, TEST_CASES, label=label)

    if save_baseline:
        # Save baseline to JSON
        with open(BASELINE_PATH, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"Baseline saved to {BASELINE_PATH}")
    else:
        # Compare with baseline
        if os.path.exists(BASELINE_PATH):
            with open(BASELINE_PATH) as f:
                baseline = json.load(f)
            compare_results(baseline, results)
        else:
            print(f"No baseline found at {BASELINE_PATH}. Run with --save-baseline first.")


if __name__ == "__main__":
    main()

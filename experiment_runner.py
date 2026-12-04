import csv
import itertools
import os
import re
import subprocess
import matplotlib.pyplot as plt

# ==========================================
# CONFIGURATION
# ==========================================
TRACE_FILES = [
    "Trace1.trc",
    "Trace2_4Evaluation.trc",
    "Corruption1.trc"
]

CACHE_SIZES = [8, 64, 256, 1024]       # KB
BLOCK_SIZES = [4, 8, 16, 64]           # Bytes
ASSOCIATIVITIES = [1, 2, 4, 8, 16]     # Ways
POLICIES = ["RR", "RND"]               # Replacement policies
PHYS_MEM_MB = 1024                     # Default Physical Memory (MB)
OS_PERCENT = 75                        # Default OS %
TIME_SLICE = 100                       # Instructions per time slice

CSV_FILENAME = "simulation_results.csv"


def find_main_script():
    """Finds main.py or main (3).py automatically."""
    for candidate in ["main.py", "main (3).py"]:
        if os.path.exists(candidate):
            return candidate
    raise FileNotFoundError("Could not find main.py in the current folder.")


def parse_output(stdout_text):
    """Reads summary from stdout and parses the full report file saved in output/."""
    data = {
        "instructions": 0,
        "accesses": 0,
        "hits": 0,
        "misses": 0,
        "compulsory_misses": 0,
        "conflict_misses": 0,
        "hit_rate": 0.0,
        "miss_rate": 0.0,
        "page_faults": 0,
        "total_cycles": 0,
        "cpi": 0.0,
        "cost": 0.0,
        "unused_pct": 0.0,
        "waste_dollars": 0.0,
    }

    patterns_stdout = {
        "instructions": (r"Instructions:\s*(\d+)", int),
        "accesses": (r"Cache accesses:\s*(\d+)", int),
        "hits": (r"Cache hits:\s*(\d+)", int),
        "misses": (r"Cache misses:\s*(\d+)", int),
        "page_faults": (r"Page faults:\s*(\d+)", int),
        "total_cycles": (r"Total cycles:\s*(\d+)", int),
        "cpi": (r"CPI:\s*([0-9.]+)", float),
    }
    for key, (pat, cast) in patterns_stdout.items():
        m = re.search(pat, stdout_text)
        if m:
            data[key] = cast(m.group(1))

    file_match = re.search(r"Output saved to:\s*(.+)", stdout_text)
    if file_match:
        out_path = file_match.group(1).strip()
        if os.path.exists(out_path):
            with open(out_path, "r", encoding="utf-8", errors="ignore") as f:
                report_text = f.read()

            comp_m = re.search(r"Compulsory Misses:\s*(\d+)", report_text)
            if comp_m:
                data["compulsory_misses"] = int(comp_m.group(1))

            conf_m = re.search(r"Conflict Misses:\s*(\d+)", report_text)
            if conf_m:
                data["conflict_misses"] = int(conf_m.group(1))

            hr_m = re.search(r"Hit Rate:\s*([0-9.]+)%", report_text)
            if hr_m:
                data["hit_rate"] = float(hr_m.group(1))

            mr_m = re.search(r"Miss Rate:\s*([0-9.]+)%", report_text)
            if mr_m:
                data["miss_rate"] = float(mr_m.group(1))

            cost_m = re.search(r"Cost:\s*\$([0-9.]+)", report_text)
            if cost_m:
                data["cost"] = float(cost_m.group(1))

            waste_m = re.search(r"Unused Cache Space:.*=\s*([0-9.]+)%\s*Waste:\s*\$([0-9.]+)", report_text)
            if waste_m:
                data["unused_pct"] = float(waste_m.group(1))
                data["waste_dollars"] = float(waste_m.group(2))

    if data["accesses"] > 0 and data["miss_rate"] == 0.0 and data["misses"] > 0:
        data["hit_rate"] = round(data["hits"] * 100.0 / data["accesses"], 4)
        data["miss_rate"] = round(data["misses"] * 100.0 / data["accesses"], 4)

    return data


def run_cache_experiments(main_script, available_traces):
    """Runs all Cache Size x Block Size x Associativity x Policy combinations."""
    results = []
    combinations = list(itertools.product(
        available_traces, CACHE_SIZES, BLOCK_SIZES, ASSOCIATIVITIES, POLICIES
    ))
    total_runs = len(combinations)
    print(f"Running {total_runs} cache experiments using '{main_script}'...")

    for idx, (trace, s, b, a, r) in enumerate(combinations, start=1):
        cmd = [
            "python", main_script,
            "-s", str(s),
            "-b", str(b),
            "-a", str(a),
            "-r", r,
            "-p", str(PHYS_MEM_MB),
            "-u", str(OS_PERCENT),
            "-n", str(TIME_SLICE),
            "-f", trace
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            print(f"[Run {idx} failed] {proc.stdout.strip()} {proc.stderr.strip()}")
            continue

        metrics = parse_output(proc.stdout)
        results.append({
            "experiment_type": "cache_sweep",
            "trace": trace,
            "cache_size_kb": s,
            "block_size_b": b,
            "associativity": a,
            "policy": r,
            "phys_mem_mb": PHYS_MEM_MB,
            "os_pct": OS_PERCENT,
            "time_slice": TIME_SLICE,
            **metrics
        })

        if idx % 25 == 0 or idx == total_runs:
            print(f"Progress: {idx}/{total_runs} runs finished...")

    return results


def run_vm_experiments(main_script, available_traces):
    """Runs multi-trace Virtual Memory stress tests to compare page faults & time slices."""
    results = []
    traces_to_use = available_traces[:3]
    vm_configs = [
        (128, 95, 10),
        (128, 95, 100),
        (128, 95, 1000),
        (128, 98, 100),
        (256, 95, 100),
        (512, 75, 100),
    ]
    print(f"Running {len(vm_configs)} Virtual Memory / Page Fault stress tests...")

    for p_mem, u_pct, n_slice in vm_configs:
        cmd = [
            "python", main_script,
            "-s", "256", "-b", "16", "-a", "4", "-r", "RR",
            "-p", str(p_mem),
            "-u", str(u_pct),
            "-n", str(n_slice)
        ]
        for t in traces_to_use:
            cmd.extend(["-f", t])

        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode == 0:
            metrics = parse_output(proc.stdout)
            results.append({
                "experiment_type": "vm_sweep",
                "trace": "+".join(traces_to_use),
                "cache_size_kb": 256,
                "block_size_b": 16,
                "associativity": 4,
                "policy": "RR",
                "phys_mem_mb": p_mem,
                "os_pct": u_pct,
                "time_slice": n_slice,
                **metrics
            })

    return results


def generate_graphs(results):
    """Generates 3 high-resolution PNG charts for the Milestone #3 report."""
    cache_rows = [r for r in results if r["experiment_type"] == "cache_sweep"]
    if not cache_rows:
        print("No cache sweep data to plot.")
        return

    first_trace = cache_rows[0]["trace"]
    subset = [r for r in cache_rows if r["trace"] == first_trace]

    # Chart 1: Miss Rate vs Cache Size & Associativity (16B Block, RR)
    plt.figure(figsize=(8, 5))
    for assoc in ASSOCIATIVITIES:
        pts = sorted(
            [r for r in subset if r["block_size_b"] == 16 and r["associativity"] == assoc and r["policy"] == "RR"],
            key=lambda x: x["cache_size_kb"]
        )
        if pts:
            plt.plot(
                [p["cache_size_kb"] for p in pts],
                [p["miss_rate"] for p in pts],
                marker="o",
                label=f"{assoc}-Way"
            )
    plt.xscale("log", base=2)
    plt.xticks(CACHE_SIZES, [f"{s} KB" for s in CACHE_SIZES])
    plt.xlabel("Cache Size (KB)")
    plt.ylabel("Miss Rate (%)")
    plt.title(f"Miss Rate vs. Cache Size & Associativity ({first_trace}, 16B Block, RR)")
    plt.legend()
    plt.grid(True, linestyle="--", alpha=0.6)
    plt.tight_layout()
    plt.savefig("chart1_miss_rate_vs_cache_size.png", dpi=300)
    plt.close()

    # Chart 2: CPI vs Block Size across Cache Sizes (4-Way, RR)
    plt.figure(figsize=(8, 5))
    for c_size in CACHE_SIZES:
        pts = sorted(
            [r for r in subset if r["cache_size_kb"] == c_size and r["associativity"] == 4 and r["policy"] == "RR"],
            key=lambda x: x["block_size_b"]
        )
        if pts:
            plt.plot(
                [p["block_size_b"] for p in pts],
                [p["cpi"] for p in pts],
                marker="s",
                label=f"{c_size} KB"
            )
    plt.xticks(BLOCK_SIZES, [f"{b} B" for b in BLOCK_SIZES])
    plt.xlabel("Block Size (Bytes)")
    plt.ylabel("CPI (Cycles Per Instruction)")
    plt.title(f"CPI vs. Block Size ({first_trace}, 4-Way, RR)")
    plt.legend()
    plt.grid(True, linestyle="--", alpha=0.6)
    plt.tight_layout()
    plt.savefig("chart2_cpi_vs_block_size.png", dpi=300)
    plt.close()

    # Chart 3: Round-Robin vs Random Replacement (16B Block, 4-Way)
    plt.figure(figsize=(8, 5))
    for pol in POLICIES:
        pts = sorted(
            [r for r in subset if r["block_size_b"] == 16 and r["associativity"] == 4 and r["policy"] == pol],
            key=lambda x: x["cache_size_kb"]
        )
        if pts:
            plt.plot(
                [p["cache_size_kb"] for p in pts],
                [p["miss_rate"] for p in pts],
                marker="^",
                label=f"Policy: {pol}"
            )
    plt.xscale("log", base=2)
    plt.xticks(CACHE_SIZES, [f"{s} KB" for s in CACHE_SIZES])
    plt.xlabel("Cache Size (KB)")
    plt.ylabel("Miss Rate (%)")
    plt.title(f"Round-Robin vs. Random Replacement ({first_trace}, 16B Block, 4-Way)")
    plt.legend()
    plt.grid(True, linestyle="--", alpha=0.6)
    plt.tight_layout()
    plt.savefig("chart3_rr_vs_rnd.png", dpi=300)
    plt.close()

    print("Charts saved: chart1_miss_rate_vs_cache_size.png, chart2_cpi_vs_block_size.png, chart3_rr_vs_rnd.png")


if __name__ == "__main__":
    main_script = find_main_script()

    existing_traces = [t for t in TRACE_FILES if os.path.exists(t)]
    if not existing_traces:
        existing_traces = sorted([f for f in os.listdir(".") if f.lower().endswith(".trc")])
    if not existing_traces:
     print("Error: No .trc files found in this folder. Place your trace files next to main.py and re-run.")
    
    else:
     print(f"Using simulator script: {main_script}")
     print(f"Found trace files: {existing_traces}")
     all_results = []
     all_results.extend(run_cache_experiments(main_script, existing_traces))
     all_results.extend(run_vm_experiments(main_script, existing_traces))
   
    if all_results:
        with open(CSV_FILENAME, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=all_results[0].keys())
            writer.writeheader()
            writer.writerows(all_results)
        print(f"Saved {len(all_results)} total runs to {CSV_FILENAME}")
        generate_graphs(all_results)
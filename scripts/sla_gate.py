#!/usr/bin/env python3
"""
SLA Quality Gate Evaluator for Apache JMeter Execution
Analyzes JMeter .jtl logs, calculates percentiles (p90, p95, p99) and error rates,
and enforces automated pipeline blocking if service level agreements are breached.

Author: Manuel Morales Calderón (https://github.com/manu-code-maker)
"""

import sys
import os
import csv
import json
import argparse
from typing import Dict, List, Any

# ANSI Colors for Terminal
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"

def calculate_percentile(values: List[float], percentile: float) -> float:
    if not values:
        return 0.0
    sorted_vals = sorted(values)
    k = (len(sorted_vals) - 1) * (percentile / 100.0)
    f = int(k)
    c = f + 1
    if c < len(sorted_vals):
        d0 = sorted_vals[f] * (c - k)
        d1 = sorted_vals[c] * (k - f)
        return round(d0 + d1, 2)
    return round(sorted_vals[-1], 2)

class JtlMetrics:
    def __init__(self, label: str):
        self.label = label
        self.elapsed_times: List[float] = []
        self.total_samples = 0
        self.error_count = 0
        self.start_time: int = 0
        self.end_time: int = 0

    def add_sample(self, elapsed: float, success: bool, timestamp: int):
        self.total_samples += 1
        self.elapsed_times.append(elapsed)
        if not success:
            self.error_count += 1
        if self.start_time == 0 or timestamp < self.start_time:
            self.start_time = timestamp
        if timestamp > self.end_time:
            self.end_time = timestamp

    @property
    def error_rate(self) -> float:
        return round((self.error_count / self.total_samples) * 100.0, 2) if self.total_samples else 0.0

    @property
    def avg_response_time(self) -> float:
        return round(sum(self.elapsed_times) / len(self.elapsed_times), 2) if self.elapsed_times else 0.0

    @property
    def min_response_time(self) -> float:
        return round(min(self.elapsed_times), 2) if self.elapsed_times else 0.0

    @property
    def max_response_time(self) -> float:
        return round(max(self.elapsed_times), 2) if self.elapsed_times else 0.0

    @property
    def p90(self) -> float:
        return calculate_percentile(self.elapsed_times, 90)

    @property
    def p95(self) -> float:
        return calculate_percentile(self.elapsed_times, 95)

    @property
    def p99(self) -> float:
        return calculate_percentile(self.elapsed_times, 99)

    @property
    def throughput_rps(self) -> float:
        duration_sec = (self.end_time - self.start_time) / 1000.0
        if duration_sec <= 0:
            duration_sec = 1.0
        return round(self.total_samples / duration_sec, 2)

def parse_jtl(jtl_path: str) -> Dict[str, JtlMetrics]:
    if not os.path.exists(jtl_path):
        raise FileNotFoundError(f"JTL log file not found: {jtl_path}")

    global_metrics = JtlMetrics("TOTAL")
    transactions: Dict[str, JtlMetrics] = {}

    with open(jtl_path, mode='r', encoding='utf-8', errors='replace') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                label = row.get('label', 'Unknown').strip()
                elapsed = float(row.get('elapsed', 0))
                success_val = row.get('success', 'true').strip().lower()
                success = success_val in ['true', '1']
                timestamp = int(row.get('timeStamp', 0))

                global_metrics.add_sample(elapsed, success, timestamp)

                if label not in transactions:
                    transactions[label] = JtlMetrics(label)
                transactions[label].add_sample(elapsed, success, timestamp)
            except (ValueError, KeyError):
                continue

    transactions["TOTAL"] = global_metrics
    return transactions

def evaluate_sla(transactions: Dict[str, JtlMetrics], sla_policy: Dict[str, Any]) -> List[Dict[str, Any]]:
    breaches = []
    global_sla = sla_policy.get("global", {})
    total_metrics = transactions.get("TOTAL")

    if not total_metrics or total_metrics.total_samples == 0:
        breaches.append({
            "target": "TOTAL",
            "metric": "Samples",
            "actual": 0,
            "threshold": "> 0",
            "message": "No test samples found in execution log."
        })
        return breaches

    # Evaluate Global SLAs
    if "maxErrorRatePercent" in global_sla and total_metrics.error_rate > global_sla["maxErrorRatePercent"]:
        breaches.append({
            "target": "TOTAL",
            "metric": "Error Rate",
            "actual": f"{total_metrics.error_rate}%",
            "threshold": f"<= {global_sla['maxErrorRatePercent']}%",
            "message": "Global error rate threshold breached."
        })

    if "maxP95Ms" in global_sla and total_metrics.p95 > global_sla["maxP95Ms"]:
        breaches.append({
            "target": "TOTAL",
            "metric": "Percentile 95",
            "actual": f"{total_metrics.p95} ms",
            "threshold": f"<= {global_sla['maxP95Ms']} ms",
            "message": "Global p95 latency threshold breached."
        })

    if "maxP99Ms" in global_sla and total_metrics.p99 > global_sla["maxP99Ms"]:
        breaches.append({
            "target": "TOTAL",
            "metric": "Percentile 99",
            "actual": f"{total_metrics.p99} ms",
            "threshold": f"<= {global_sla['maxP99Ms']} ms",
            "message": "Global p99 latency threshold breached."
        })

    # Evaluate Per-Transaction SLAs
    tx_sla_map = sla_policy.get("transactions", {})
    for tx_name, rules in tx_sla_map.items():
        if tx_name in transactions:
            tx = transactions[tx_name]
            if "maxP95Ms" in rules and tx.p95 > rules["maxP95Ms"]:
                breaches.append({
                    "target": tx_name,
                    "metric": "p95 Latency",
                    "actual": f"{tx.p95} ms",
                    "threshold": f"<= {rules['maxP95Ms']} ms",
                    "message": f"Transaction '{tx_name}' p95 latency breached."
                })
            if "maxErrorRatePercent" in rules and tx.error_rate > rules["maxErrorRatePercent"]:
                breaches.append({
                    "target": tx_name,
                    "metric": "Error Rate",
                    "actual": f"{tx.error_rate}%",
                    "threshold": f"<= {rules['maxErrorRatePercent']}%",
                    "message": f"Transaction '{tx_name}' error rate breached."
                })

    return breaches

def print_summary_table(transactions: Dict[str, JtlMetrics], breaches: List[Dict[str, Any]]):
    print(f"\n{BOLD}{CYAN}========================================================================================{RESET}")
    print(f"{BOLD}{CYAN}             APACHE JMETER PERFORMANCE & SLA QUALITY GATE REPORT                        {RESET}")
    print(f"{BOLD}{CYAN}========================================================================================{RESET}")
    
    header = f"{'TRANSACTION / LABEL':<28} | {'SAMPLES':<7} | {'AVG (ms)':<8} | {'p90 (ms)':<8} | {'p95 (ms)':<8} | {'p99 (ms)':<8} | {'ERR %':<6} | {'RPS':<6}"
    print(BOLD + header + RESET)
    print("-" * 92)

    for label, m in transactions.items():
        if label == "TOTAL":
            continue
        line = f"{label:<28} | {m.total_samples:<7} | {m.avg_response_time:<8.1f} | {m.p90:<8.1f} | {m.p95:<8.1f} | {m.p99:<8.1f} | {m.error_rate:<6.2f} | {m.throughput_rps:<6.1f}"
        print(line)

    print("-" * 92)
    tot = transactions["TOTAL"]
    total_line = f"{BOLD}{tot.label:<28} | {tot.total_samples:<7} | {tot.avg_response_time:<8.1f} | {tot.p90:<8.1f} | {tot.p95:<8.1f} | {tot.p99:<8.1f} | {tot.error_rate:<6.2f} | {tot.throughput_rps:<6.1f}{RESET}"
    print(total_line)
    print(f"{CYAN}========================================================================================{RESET}\n")

    if breaches:
        print(f"{BOLD}{RED}❌ QUALITY GATE FAILED - {len(breaches)} SLA BREACH(ES) DETECTED:{RESET}")
        for b in breaches:
            print(f"  {RED}✖ [{b['target']}] {b['metric']}: {b['actual']} (Threshold: {b['threshold']}) - {b['message']}{RESET}")
        print()
    else:
        print(f"{BOLD}{GREEN}✅ QUALITY GATE PASSED: All latency, throughput, and error rate SLAs respected.{RESET}\n")

def generate_markdown_summary(transactions: Dict[str, JtlMetrics], breaches: List[Dict[str, Any]], out_path: str):
    tot = transactions["TOTAL"]
    status_badge = "🟢 **PASSED**" if not breaches else "🔴 **FAILED**"
    
    md = [
        f"## 🚀 JMeter Performance Quality Gate: {status_badge}\n",
        f"- **Total Requests:** {tot.total_samples}",
        f"- **Avg Response Time:** {tot.avg_response_time} ms",
        f"- **Percentile 95 (p95):** {tot.p95} ms",
        f"- **Percentile 99 (p99):** {tot.p99} ms",
        f"- **Error Rate:** {tot.error_rate}%",
        f"- **Throughput:** {tot.throughput_rps} RPS\n",
        "### 📊 Breakdown by Transaction\n",
        "| Transaction | Samples | Avg (ms) | p90 (ms) | p95 (ms) | p99 (ms) | Error % | Throughput |",
        "|---|---|---|---|---|---|---|---|"
    ]

    for label, m in transactions.items():
        if label == "TOTAL":
            continue
        md.append(f"| `{label}` | {m.total_samples} | {m.avg_response_time} | {m.p90} | {m.p95} | {m.p99} | {m.error_rate}% | {m.throughput_rps} RPS |")

    md.append(f"| **`TOTAL`** | **{tot.total_samples}** | **{tot.avg_response_time}** | **{tot.p90}** | **{tot.p95}** | **{tot.p99}** | **{tot.error_rate}%** | **{tot.throughput_rps} RPS** |\n")

    if breaches:
        md.append("### ❌ SLA Violations\n")
        md.append("| Target | Metric | Actual | Threshold | Description |")
        md.append("|---|---|---|---|---|")
        for b in breaches:
            md.append(f"| `{b['target']}` | {b['metric']} | `{b['actual']}` | `{b['threshold']}` | {b['message']} |")

    with open(out_path, mode='w', encoding='utf-8') as f:
        f.write("\n".join(md) + "\n")

def main():
    # Emoji/ANSI output must not crash on legacy consoles (e.g. cp1252 on Windows)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Evaluate JMeter JTL results against SLA rules.")
    parser.add_argument("--jtl", required=True, help="Path to JMeter results JTL file")
    parser.add_argument("--sla", required=True, help="Path to SLA thresholds JSON configuration")
    parser.add_argument("--markdown", help="Optional path to output GitHub Step Summary markdown")
    args = parser.parse_args()

    with open(args.sla, 'r', encoding='utf-8') as f:
        sla_policy = json.load(f)

    transactions = parse_jtl(args.jtl)
    breaches = evaluate_sla(transactions, sla_policy)
    print_summary_table(transactions, breaches)

    if args.markdown:
        generate_markdown_summary(transactions, breaches, args.markdown)

    sys.exit(1 if breaches else 0)

if __name__ == "__main__":
    main()

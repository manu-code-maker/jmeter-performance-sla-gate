# Agentic Governance Constitution: Performance & SLA Quality Gate

This repository enforces strict performance engineering and reliability standards for human engineers and AI coding agents.

---

## 1. Absolute Invariants (WON'T)

1. **NO GUI Execution in Automation**:
   - The JMeter graphical interface (`jmeter.bat` or GUI) is strictly restricted to local script design.
   - Any automated execution must be strictly **Non-GUI** (`jmeter -n -t ... -l ...`).
2. **NO Reliance on Arithmetic Mean**:
   - Never evaluate system health using average response times alone. Outliers hide severe user degradation.
   - Quality gates must always evaluate **p90, p95, and p99 percentiles**.
3. **NO Hardcoded Endpoints or Credentials**:
   - Plans must parametrize host, port, concurrency, and ramp-up using CLI properties (`${__P(host,localhost)}`).
   - Dynamic user credentials must resolve via `data/*.csv`.
4. **NO Unenforced Performance Testing**:
   - Executing a load test without an automated pass/fail gate is forbidden.
   - Every test execution must trigger `scripts/sla_gate.py` to evaluate SLA compliance.

---

## 2. Mandatory Patterns (MUST)

### A. Non-GUI Execution Standard
```bash
jmeter -n -t plans/<plan>.jmx -l reports/results.jtl -e -o reports/html-dashboard
```

### B. Automated SLA Evaluation
```bash
python scripts/sla_gate.py --jtl reports/results.jtl --sla config/sla-thresholds.json
```

### C. Containerized Isolation
Always provide Docker configurations to ensure performance tests execute uniformly across developer machines and cloud CI runners.

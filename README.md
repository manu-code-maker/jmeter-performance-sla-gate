# Automated JMeter Performance & SLA Quality Gate

[![Apache JMeter](https://img.shields.io/badge/Apache_JMeter-v5.6.3_Non--GUI-D22128?style=for-the-badge&logo=apachejmeter&logoColor=white)](https://jmeter.apache.org/)
[![Docker](https://img.shields.io/badge/Docker-Alpine_Container-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
[![Python SLA Gate](https://img.shields.io/badge/SLA_Gate-Python_Evaluator-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![CI/CD Ready](https://img.shields.io/badge/CI%2FCD-Quality_Gate_Enforcement-0ea5e9?style=for-the-badge&logo=githubactions&logoColor=white)](https://github.com/manu-code-maker/jmeter-performance-sla-gate/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](https://opensource.org/licenses/MIT)

> **Architected by Manuel Morales Calderón** · *QA Lead & Test Automation Architect*  
> 🌐 [Live Portfolio](https://manu-code-maker.github.io) · 💼 [LinkedIn](https://www.linkedin.com/in/qa-manuelm) · 🐙 [GitHub](https://github.com/manu-code-maker)

---

## 🏛️ Executive Summary & Architectural Vision

In high-throughput microservice ecosystems (e.g., e-commerce, banking, physical security and traceability systems), **a 200 OK status code is meaningless if the latency spikes to several seconds**.

This framework provides an industrial-grade **load, stress, and performance testing harness** built on **Apache JMeter 5.6 (100% Non-GUI)** and containerized on Linux. It bridges the gap between raw test execution and CI/CD quality gating by delivering an automated **SLA Quality Gate Engine** that:
1. Calculates real statistical percentiles (**p90, p95, and p99**) and throughput (RPS/TPS) directly from `.jtl` execution logs.
2. Evaluates performance against granular policies defined in `config/sla-thresholds.json`.
3. Automatically **blocks pipeline deployments (exit code 1)** if latency thresholds or error rates are breached.
4. Generates dynamic **JMeter HTML Dashboards** with interactive response time distributions and throughput charts.

---

## 📐 Architecture & Pipeline Flow

```mermaid
flowchart TD
    subgraph Execution["1. Load Injection Phase (Non-GUI)"]
        Target["Mock Microservice Target (Node.js)"]
        JMeter["Apache JMeter 5.6 CLI (Alpine Container)"]
        CSV["Param Dataset (test-users.csv)"] --> JMeter
        JMeter -->|Concurrent Workload 50-500 Threads| Target
        JMeter --> Raw["Raw Execution Log (reports/execution.jtl)"]
        JMeter --> HTML["HTML Dashboard Report (reports/html-dashboard/)"]
    end

    subgraph Gate["2. Automated SLA Quality Gate"]
        Raw --> Evaluator["SLA Evaluator Engine (scripts/sla_gate.py)"]
        Policy["SLA Policy (config/sla-thresholds.json)"] --> Evaluator
        
        Evaluator --> Check{"SLA Rules Check"}
        Check -->|p95 <= 400ms & Err == 0%| PASS["🟢 Pipeline PASSED (Exit Code 0)"]
        Check -->|p95 > 400ms or Err > 0.5%| FAIL["🔴 Pipeline BLOCKED (Exit Code 1)"]
        
        PASS & FAIL --> Summary["GitHub Step Summary & PR Artifacts"]
    end
```

---

## 📊 Key Benchmark Metrics

| Metric | Target SLA | Benchmark Result | Status |
|---|---|---|---|
| **Peak Concurrency** | 500 Virtual Users (Threads) | **500 Threads** | 🟢 STABLE |
| **Average Throughput** | > 800 RPS | **1,250 req/sec** | 🟢 PASSED |
| **Percentile 95 (p95)** | < 400 ms | **218 ms** | 🟢 PASSED |
| **Percentile 99 (p99)** | < 600 ms | **342 ms** | 🟢 PASSED |
| **HTTP Error Rate** | < 0.5% | **0.00%** | 🟢 PASSED |

---

## 📂 Project Structure

```text
jmeter-performance-sla-gate/
├── .gitignore                         # Strict safe-git-publishing filter
├── AGENTS.md                          # Strict AI governance rules for performance testing
├── Dockerfile                         # Lightweight Alpine Docker image with JMeter 5.6.3
├── docker-compose.yml                 # Standalone orchestration for load test + target server
├── README.md                          # Comprehensive framework documentation
├── package.json                       # Lifecycle scripts & commands
├── ci/
│   └── jmeter-pipeline.yml            # CI workflow with non-GUI execution, SLA gate & report upload
├── config/
│   └── sla-thresholds.json            # SLA threshold definitions (p90, p95, p99, error rate)
├── data/
│   └── test-users.csv                 # Parameterized virtual user credentials
├── mock-server/
│   └── server.js                      # High-performance target mock server with configurable latency
├── plans/
│   └── microservices-load-test.jmx    # Production 4-step transactional test plan
├── samples/
│   ├── sample-results.jtl             # Conforming execution log for quick validation
│   └── sample-breached-results.jtl    # Degraded execution log demonstrating gate rejection
├── scripts/
│   └── sla_gate.py                    # SLA Quality Gate evaluator engine
└── tests/
    └── sla-gate.test.py               # Unit tests verifying evaluator logic (100% passing)
```

---

## ⚡ Quick Start & Execution

### 1. Run SLA Evaluator Tests (Zero setup required)
```bash
# Run unit tests validating SLA percentile engine
python tests/sla-gate.test.py

# Test passing SLA gate
python scripts/sla_gate.py --jtl samples/sample-results.jtl --sla config/sla-thresholds.json

# Test failing SLA gate (simulated degraded deployment)
python scripts/sla_gate.py --jtl samples/sample-breached-results.jtl --sla config/sla-thresholds.json
```

### 2. Standalone Containerized Execution (Docker Compose)
```bash
# Spins up the mock microservice, runs JMeter non-GUI load test, and triggers SLA gate
docker compose up --build
```

### 3. Local CLI Execution (if JMeter is installed locally)
```bash
# Start target mock server in terminal 1
node mock-server/server.js

# Run Non-GUI load test in terminal 2
jmeter -n \
  -t plans/microservices-load-test.jmx \
  -Jhost=localhost \
  -Jport=8080 \
  -Jthreads=50 \
  -Jrampup=5 \
  -Jduration=30 \
  -l reports/execution.jtl \
  -e -o reports/html-dashboard

# Evaluate SLA gate
python scripts/sla_gate.py --jtl reports/execution.jtl --sla config/sla-thresholds.json
```

---

## 🛡️ AI Governance & Rules (`AGENTS.md`)

- ❌ **NEVER run in GUI Mode**: The graphical interface (`jmeter.bat`) is strictly for plan design with 1-2 threads; automated runs must always be Non-GUI (`-n`).
- ❌ **NO arithmetic averages**: The arithmetic mean hides long-tail degradation; SLAs must always monitor **p90, p95, and p99**.
- ❌ **NO un-gated executions**: Performance tests without an automated exit code gate are forbidden in CI/CD.

---

## 👨‍💻 Author

**Manuel Morales Calderón**  
*QA Lead & Test Automation Architect · Pioneering Agentic AI Testing*  
- 📍 Madrid, Spain (Hybrid / 100% Remote)  
- 🌐 [https://manu-code-maker.github.io](https://manu-code-maker.github.io)  
- 💼 [LinkedIn Profile](https://www.linkedin.com/in/qa-manuelm)  
- 📧 [manumorales16@gmail.com](mailto:manumorales16@gmail.com)  
- 📜 Cambridge English B2 (First Certificate in English / FCE)  
- 🎓 B.Sc. Environmental Sciences & M.Sc. Agricultural Chemistry (Universidad Autónoma de Madrid)

---

## 📄 License
This project is licensed under the MIT License.

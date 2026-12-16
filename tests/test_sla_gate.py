import unittest
import os
import sys

# Add scripts directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../scripts')))
import json
import subprocess
import tempfile
from sla_gate import calculate_percentile, parse_jtl, evaluate_sla, JtlMetrics, JtlFormatError

class TestSlaGateEvaluator(unittest.TestCase):
    def test_percentile_calculation(self):
        # 10 values: 10, 20, 30, ..., 100
        values = [float(x * 10) for x in range(1, 11)]
        p50 = calculate_percentile(values, 50)
        p90 = calculate_percentile(values, 90)
        p95 = calculate_percentile(values, 95)
        p99 = calculate_percentile(values, 99)

        self.assertEqual(p50, 55.0)
        self.assertEqual(p90, 91.0)
        self.assertAlmostEqual(p95, 95.5, delta=0.5)
        self.assertAlmostEqual(p99, 99.1, delta=0.5)

    def test_jtl_metrics_aggregation(self):
        m = JtlMetrics("TEST_TX")
        m.add_sample(100, True, 1000)
        m.add_sample(200, True, 2000)
        m.add_sample(300, False, 3000)

        self.assertEqual(m.total_samples, 3)
        self.assertEqual(m.error_count, 1)
        self.assertAlmostEqual(m.error_rate, 33.33, delta=0.1)
        self.assertEqual(m.avg_response_time, 200.0)
        self.assertEqual(m.min_response_time, 100.0)
        self.assertEqual(m.max_response_time, 300.0)

    def test_evaluate_conforming_sla(self):
        policy = {
            "global": {
                "maxErrorRatePercent": 1.0,
                "maxP95Ms": 300
            }
        }
        txs = {"TOTAL": JtlMetrics("TOTAL")}
        txs["TOTAL"].add_sample(100, True, 1000)
        txs["TOTAL"].add_sample(120, True, 2000)
        txs["TOTAL"].add_sample(140, True, 3000)

        breaches = evaluate_sla(txs, policy)
        self.assertEqual(len(breaches), 0)

    def test_evaluate_breached_sla(self):
        policy = {
            "global": {
                "maxErrorRatePercent": 0.0,
                "maxP95Ms": 200
            }
        }
        txs = {"TOTAL": JtlMetrics("TOTAL")}
        txs["TOTAL"].add_sample(100, True, 1000)
        txs["TOTAL"].add_sample(250, True, 2000)
        txs["TOTAL"].add_sample(400, False, 3000)

        breaches = evaluate_sla(txs, policy)
        self.assertGreaterEqual(len(breaches), 2)
        metrics = [b["metric"] for b in breaches]
        self.assertIn("Error Rate", metrics)
        self.assertIn("Percentile 95", metrics)

HEADER = "timeStamp,elapsed,label,success\n"

def write_tmp(content, suffix=".jtl"):
    f = tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False, encoding="utf-8")
    f.write(content)
    f.close()
    return f.name

def metrics_from(values, success=True, label="TOTAL"):
    m = JtlMetrics(label)
    for i, v in enumerate(values):
        m.add_sample(v, success, 1000 * (i + 1))
    return m

class TestGateFailsClosed(unittest.TestCase):
    def test_avg_p90_and_throughput_rules_are_enforced(self):
        txs = {"TOTAL": metrics_from([500.0] * 10)}  # slow, ~1.1 RPS
        policy = {"global": {"maxAvgResponseTimeMs": 250, "maxP90Ms": 350, "minThroughputRps": 20}}
        metrics = {b["metric"] for b in evaluate_sla(txs, policy)}
        self.assertEqual(metrics, {"Avg Response Time", "Percentile 90", "Throughput"})

    def test_transaction_without_samples_is_a_breach(self):
        txs = {"TOTAL": metrics_from([100.0] * 3)}
        policy = {"global": {}, "transactions": {"04_CheckoutOrder": {"maxP95Ms": 450}}}
        breaches = evaluate_sla(txs, policy)
        self.assertEqual(len(breaches), 1)
        self.assertEqual(breaches[0]["target"], "04_CheckoutOrder")

    def test_unknown_policy_key_raises(self):
        txs = {"TOTAL": metrics_from([100.0] * 3)}
        with self.assertRaises(JtlFormatError):
            evaluate_sla(txs, {"global": {"maxP95": 300}})  # typo: missing "Ms"

    def test_malformed_rows_are_reported(self):
        path = write_tmp(HEADER + "1000,100,A,true\n2000,abc,A,true\n3000,120,A,maybe\n4000,130,A,true\n")
        txs = parse_jtl(path)
        self.assertEqual(txs["TOTAL"].total_samples, 2)
        self.assertEqual(txs["TOTAL"].malformed_rows, 2)
        breaches = evaluate_sla(txs, {"global": {}})
        self.assertIn("Malformed rows", [b["metric"] for b in breaches])

    def test_missing_required_column_raises(self):
        path = write_tmp("timeStamp,elapsed,label\n1000,100,A\n")
        with self.assertRaises(JtlFormatError):
            parse_jtl(path)

    def test_empty_results_file_is_a_breach(self):
        txs = parse_jtl(write_tmp(HEADER))
        self.assertEqual(evaluate_sla(txs, {"global": {}})[0]["metric"], "Samples")

    def test_cli_exit_codes(self):
        script = os.path.join(os.path.dirname(__file__), "..", "scripts", "sla_gate.py")
        sla = write_tmp(json.dumps({"global": {"maxP95Ms": 300}}), ".json")
        good = write_tmp(HEADER + "1000,100,A,true\n2000,120,A,true\n")
        bad = write_tmp(HEADER + "1000,100,A,true\n2000,900,A,true\n")
        broken = write_tmp("timeStamp,elapsed\n1000,100\n")
        def run(jtl):
            return subprocess.run([sys.executable, script, "--jtl", jtl, "--sla", sla],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace").returncode
        self.assertEqual(run(good), 0)
        self.assertEqual(run(bad), 1)
        self.assertEqual(run(broken), 2)
        self.assertEqual(run("does-not-exist.jtl"), 2)


if __name__ == '__main__':
    unittest.main()

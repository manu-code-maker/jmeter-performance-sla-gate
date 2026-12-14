import unittest
import os
import sys

# Add scripts directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../scripts')))
from sla_gate import calculate_percentile, parse_jtl, evaluate_sla, JtlMetrics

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

if __name__ == '__main__':
    unittest.main()

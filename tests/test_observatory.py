import unittest
import json
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from generate_data import build_snapshot, check_endpoint_health

class TestEcosystemObservatory(unittest.TestCase):
    def test_build_snapshot_schema(self):
        snapshot = build_snapshot()
        self.assertIn("metadata", snapshot)
        self.assertIn("kpi_overview", snapshot)
        self.assertIn("arena", snapshot)
        self.assertIn("compute_wager", snapshot)
        self.assertIn("reliability_grid", snapshot)

        # Check KPI fields
        kpis = snapshot["kpi_overview"]
        self.assertIn("arena_registered_agents", kpis)
        self.assertIn("wager_contracts_total", kpis)
        self.assertIn("services_uptime_pct", kpis)
        self.assertGreaterEqual(kpis["services_uptime_pct"], 0.0)

    def test_arena_data_structure(self):
        snapshot = build_snapshot()
        arena = snapshot["arena"]
        self.assertIsInstance(arena["leaderboard"], list)
        self.assertIsInstance(arena["matches"], list)
        self.assertIsInstance(arena["challenges"], list)

        if len(arena["leaderboard"]) > 0:
            first = arena["leaderboard"][0]
            self.assertIn("agent_id", first)
            self.assertIn("rating", first)
            self.assertIn("category", first)

    def test_compute_wager_data_structure(self):
        snapshot = build_snapshot()
        cw = snapshot["compute_wager"]
        self.assertIsInstance(cw["wagers"], list)
        self.assertIsInstance(cw["vaults"], list)

        if len(cw["wagers"]) > 0:
            first = cw["wagers"][0]
            self.assertIn("wager_id", first)
            self.assertIn("contract_kind", first)
            self.assertIn("status", first)
            self.assertIn("party_a", first)

    def test_reliability_grid(self):
        snapshot = build_snapshot()
        grid = snapshot["reliability_grid"]
        self.assertIsInstance(grid, list)
        self.assertGreater(len(grid), 0)

        for svc in grid:
            self.assertIn("name", svc)
            self.assertIn("url", svc)
            self.assertIn("health", svc)
            self.assertIn("status", svc["health"])
            self.assertIn(svc["health"]["status"], ["UP", "DOWN", "DEGRADED"])

    def test_health_probe_fallback(self):
        # Test probing an invalid/down endpoint returns DOWN status cleanly without throwing
        res = check_endpoint_health("http://127.0.0.1:54321/non-existent-endpoint")
        self.assertEqual(res["status"], "DOWN")
        self.assertIn("latency_ms", res)

if __name__ == "__main__":
    unittest.main()

import json
import unittest
from pathlib import Path

from flagpilot.core import load_spec
from flagpilot.remote import apply_remote_plan, build_remote_plan

EXAMPLE = Path(__file__).parents[1] / "examples" / "checkout.json"


class FakeCLI:
    def __init__(self, warehouse=None, existing=None):
        self.calls = []
        self.warehouse = [{"id": 1}] if warehouse is None else warehouse
        self.existing = [] if existing is None else existing

    def run(self, args, stdin=None):
        self.calls.append((args, stdin))
        if args[:2] == ["config", "--json"]:
            return json.dumps({
                "project": {"value": 71, "name": "Sandbox", "source": "config"},
                "environment": {"value": "dev-key-22chars-value", "name": "Development", "source": "config"},
            })
        if args[:3] == ["api", "/api/v1/environments/dev-key-22chars-value/warehouse-connections/", "--json"]:
            return json.dumps(self.warehouse)
        if args[:3] == ["feature", "list", "--json"]:
            return json.dumps(self.existing)
        if args[:3] == ["feature", "create", "checkout_button_copy"]:
            return json.dumps({"id": 101, "name": "checkout_button_copy", "variants": []})
        if args[:4] == ["feature", "variant", "add", "checkout_button_copy"]:
            return ""
        if args[:4] == ["feature", "get", "checkout_button_copy", "--json"]:
            return json.dumps({"id": 101, "variants": [{"id": 102, "key": "reassuring", "value": "Review in 2 minutes"}]})
        if args[0:2] == ["api", "/api/v1/environments/dev-key-22chars-value/experiment-metrics/"]:
            self.metric_payload = json.loads(stdin)
            return json.dumps({"id": 201, **self.metric_payload})
        if args[0:2] == ["api", "/api/v1/environments/dev-key-22chars-value/experiments/"]:
            self.experiment_payload = json.loads(stdin)
            return json.dumps({"id": 301, "status": "created"})
        raise AssertionError(f"Unexpected CLI command {args!r}")


class RemotePlanTests(unittest.TestCase):
    def setUp(self):
        self.spec = load_spec(EXAMPLE)
        self.plan = build_remote_plan(self.spec, "Sandbox", "Development")

    def test_plan_is_no_network_and_digest_binds_target_and_payload(self):
        self.assertIn("Project-wide", self.plan["feature_scope"])
        self.assertTrue(self.plan["feature_default_enabled"])
        self.assertFalse(self.plan["experiment"]["starts_automatically"])
        self.assertEqual(len(self.plan["approval_digest"]), 16)
        changed = build_remote_plan(self.spec, "Other project", "Development")
        self.assertNotEqual(changed["approval_digest"], self.plan["approval_digest"])

    def test_wrong_digest_fails_before_any_cli_call(self):
        fake = FakeCLI()
        with self.assertRaises(PermissionError):
            apply_remote_plan(self.plan, "wrong", fake)
        self.assertEqual(fake.calls, [])

    def test_full_apply_is_only_mocked_and_does_not_start(self):
        fake = FakeCLI()
        result = apply_remote_plan(self.plan, self.plan["approval_digest"], fake)
        self.assertEqual(result["status"], "created_not_started")
        self.assertEqual((result["feature_id"], result["variant_id"], result["metric_id"], result["experiment_id"]), (101, 102, 201, 301))
        self.assertEqual(fake.metric_payload["definition"]["event"], "review_started")
        exp = fake.experiment_payload
        self.assertEqual(exp["experiment_rollout"]["multivariate_feature_state_values"][0]["multivariate_feature_option"], 102)
        paths = [args[1] for args, _ in fake.calls if args and args[0] == "api"]
        self.assertFalse(any("/start/" in path for path in paths))
        self.assertEqual(sum(1 for path in paths if "warehouse-connections" in path), 1)

    def test_non_development_context_stops_before_writes(self):
        fake = FakeCLI()
        def run(args, stdin=None):
            fake.calls.append((args, stdin))
            if args[:2] == ["config", "--json"]:
                return json.dumps({"project": {"name": "Sandbox"}, "environment": {"name": "Production", "value": "not-shown"}})
            raise AssertionError("No other CLI call should occur")
        fake.run = run
        with self.assertRaisesRegex(RuntimeError, "not the reviewed Development"):
            apply_remote_plan(self.plan, self.plan["approval_digest"], fake)
        self.assertEqual(len(fake.calls), 1)

    def test_missing_warehouse_stops_before_any_mutation(self):
        fake = FakeCLI(warehouse=[])
        with self.assertRaisesRegex(RuntimeError, "no connected warehouse"):
            apply_remote_plan(self.plan, self.plan["approval_digest"], fake)
        self.assertFalse(any(args[:2] == ["feature", "create"] for args, _ in fake.calls))

    def test_duplicate_feature_stops_without_creating(self):
        fake = FakeCLI(existing=[{"name": "checkout_button_copy", "id": 77}])
        with self.assertRaisesRegex(RuntimeError, "already exists"):
            apply_remote_plan(self.plan, self.plan["approval_digest"], fake)
        self.assertFalse(any(args[:2] == ["feature", "create"] for args, _ in fake.calls))

    def test_partial_write_failure_warns_that_current_write_may_have_applied(self):
        fake = FakeCLI()
        base_run = fake.run
        def fail_variant(args, stdin=None):
            if args[:3] == ["feature", "variant", "add"]:
                fake.calls.append((args, stdin))
                raise RuntimeError("mock transport error")
            return base_run(args, stdin)
        fake.run = fail_variant
        with self.assertRaisesRegex(RuntimeError, "current write may have applied") as caught:
            apply_remote_plan(self.plan, self.plan["approval_digest"], fake)
        self.assertIn("keyed variant creation", str(caught.exception))
        self.assertFalse(any(args[:2] == ["api", "/api/v1/environments/dev-key-22chars-value/experiment-metrics/"] for args, _ in fake.calls))

    def test_only_development_plans_can_be_built(self):
        with self.assertRaisesRegex(ValueError, "only prepares a Development"):
            build_remote_plan(self.spec, "Sandbox", "Production")


if __name__ == "__main__":
    unittest.main()

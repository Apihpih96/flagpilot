import json
import tempfile
import unittest
from pathlib import Path
from flagpilot.core import build_plan, load_spec, simulate, validate_spec, live_config_status, make_sdk_example

EXAMPLE = Path(__file__).parents[1] / "examples" / "checkout.json"

class FlagPilotTests(unittest.TestCase):
    def setUp(self):
        self.spec = load_spec(EXAMPLE)

    def test_example_validates(self):
        validate_spec(self.spec)

    def test_plan_has_review_gate_and_correct_payload(self):
        plan = build_plan(self.spec)
        self.assertEqual(len(plan["approval_digest"]), 16)
        self.assertEqual(plan["metric"]["definition"]["event"], "review_started")
        self.assertEqual(plan["experiment"]["experiment_rollout"]["feature_state_value"]["value"], "Start your review")
        self.assertIn("Do not start the experiment", " ".join(plan["mutations"]))

    def test_digest_is_deterministic(self):
        self.assertEqual(build_plan(self.spec)["approval_digest"], build_plan(self.spec)["approval_digest"])

    def test_reserved_control_variant_rejected(self):
        self.spec["variation"]["key"] = "control"
        with self.assertRaisesRegex(ValueError, "reserved"):
            validate_spec(self.spec)

    def test_metric_key_validation(self):
        self.spec["metric"] = "review-started!"
        with self.assertRaisesRegex(ValueError, "letters"):
            validate_spec(self.spec)

    def test_bad_allocation_rejected(self):
        self.spec["treatment_allocation_percent"] = 100
        with self.assertRaisesRegex(ValueError, "1 and 99"):
            validate_spec(self.spec)

    def test_demo_is_repeatable_and_honestly_labeled(self):
        a = simulate(self.spec, n=300, seed=5)
        b = simulate(self.spec, n=300, seed=5)
        self.assertEqual(a, b)
        self.assertIn("SIMULATED", a["mode"])
        self.assertEqual(a["control"]["identities"] + a["treatment"]["identities"], 300)

    def test_live_check_is_disabled_without_explicit_flag_and_network_free(self):
        result = live_config_status({})
        self.assertFalse(result["ready"])
        self.assertFalse(result["live_events_enabled"])
        self.assertEqual(result["required_missing"], ["FLAGSMITH_ENVIRONMENT_KEY"])

    def test_live_check_requires_flag_and_config_but_still_only_checks_presence(self):
        env = {"FLAGSMITH_ENVIRONMENT_KEY": "present", "FLAGSMITH_API_URL": "present", "FLAGPILOT_ALLOW_LIVE_EVENTS": "1"}
        result = live_config_status(env)
        self.assertTrue(result["ready"])
        self.assertIn("no network requests", result["mode"])

    def test_sdk_example_uses_exact_metric_name_and_no_secret(self):
        code = make_sdk_example(self.spec)
        self.assertIn("review_started", code)
        self.assertIn("identify(", code)
        self.assertNotIn("sk_", code)

    def test_sample_json_loads(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "spec.json"
            target.write_text(json.dumps(self.spec), encoding="utf-8")
            self.assertEqual(load_spec(target)["feature_key"], "checkout_button_copy")

if __name__ == "__main__":
    unittest.main()

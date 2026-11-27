"""Pure planning and synthetic-demo functions. No network or credentials."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from typing import Any


def load_spec(path: str | Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        spec = json.load(f)
    validate_spec(spec)
    return spec


def validate_spec(spec: dict[str, Any]) -> None:
    required = ("name", "feature_key", "hypothesis", "control_value", "variation", "metric")
    missing = [k for k in required if not spec.get(k)]
    if missing:
        raise ValueError("Missing required fields: " + ", ".join(missing))
    for key in ("feature_key", "metric"):
        value = spec[key]
        if not isinstance(value, str) or not value or not value.replace("_", "").isalnum() or not value.isascii():
            raise ValueError(f"{key} must contain only letters, digits, and underscores")
    if "event" in spec and spec["event"] is not None:
        ev = spec["event"]
        if not isinstance(ev, str) or not ev or not ev.replace("_", "").isalnum() or not ev.isascii():
            raise ValueError("event must contain only letters, digits, and underscores")
    variation = spec["variation"]
    if not isinstance(variation, dict) or not variation.get("key") or not variation.get("value"):
        raise ValueError("variation requires a non-empty key and value")
    if variation["key"] == "control":
        raise ValueError("'control' is reserved for the feature's default value")
    if variation["value"] == spec["control_value"]:
        raise ValueError("control and treatment values must differ")
    allocation = spec.get("treatment_allocation_percent", 50)
    if type(allocation) is not int or not 1 <= allocation <= 99:
        raise ValueError("treatment_allocation_percent must be an integer between 1 and 99")
    if spec.get("metric_direction", "up") not in ("up", "down"):
        raise ValueError("metric_direction must be 'up' or 'down'")


def build_plan(spec: dict[str, Any]) -> dict[str, Any]:
    validate_spec(spec)
    allocation = spec.get("treatment_allocation_percent", 50)
    event = spec.get("event") or spec["metric"]
    body_metric = {
        "name": spec["metric"],
        "aggregation": "occurrence",
        "direction": spec.get("metric_direction", "up"),
        "definition": {"version": 1, "event": event},
    }
    body_experiment = {
        "feature": "<created-feature-id>",
        "name": spec["name"],
        "hypothesis": spec["hypothesis"],
        "metrics": [{"metric": "<created-metric-id>", "expected_direction": "increase" if spec.get("metric_direction", "up") == "up" else "decrease"}],
        "experiment_rollout": {
            "enabled": True,
            "rollout_percentage": 100,
            "feature_state_value": {"type": "string", "value": spec["control_value"]},
            "multivariate_feature_state_values": [
                {"multivariate_feature_option": "<created-variation-id>", "percentage_allocation": allocation}
            ],
        },
    }
    content = {
        "project": spec["name"],
        "feature_key": spec["feature_key"],
        "default_control": spec["control_value"],
        "treatment": spec["variation"],
        "metric": body_metric,
        "experiment": body_experiment,
        "safety": [
            "Preview the proposed configuration before any change.",
            "Never start an experiment without an explicit matching approval digest.",
            "Do not send secrets to the model, repository, or demo output.",
            "Verify the warehouse, feature, metric, and experiment after creation.",
        ],
        "setup_commands": [
            "flagsmith --version (must be v2 or later)",
            "flagsmith login",
            "flagsmith project list",
            "flagsmith environment list --project <project>",
            "flagsmith init --project <project> --environment <environment key>",
        ],
        "mutations": [
            f"flagsmith feature create {spec['feature_key']} --value {spec['control_value']} --enabled",
            f"flagsmith feature variant add {spec['feature_key']} --value {spec['variation']['value']} --key {spec['variation']['key']} --weight 0",
            f"POST api/v1/environments/<environment-key>/experiment-metrics/ with the metric payload",
            f"POST api/v1/environments/<environment-key>/experiments/ with the experiment payload after resolving ids",
            "Do not start the experiment until code is reviewed and instrumented.",
        ],
        "sdk_notes": {
            "supported_browser_sdk": "@flagsmith/flagsmith 12.4.0+",
            "initialise": "enableEvents: true; identify each user before evaluation",
            "exposure": "getExperimentFlag(feature_key) at the point the user sees the variant",
            "conversion": f"track the exact case-sensitive event '{event}' for the same identity",
            "finish": "flushEvents() before the page exits",
            "mode": "remote evaluation only; experiment needs identified users and a connected warehouse",
        },
        "demo_truth": "The included local simulation uses synthetic identities and is not real Flagsmith traffic or evidence of user impact.",
    }
    canonical = json.dumps(content, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode()).hexdigest()[:16]
    return {"approval_digest": digest, **content}


def simulate(spec: dict[str, Any], n: int = 300, seed: int = 17) -> dict[str, Any]:
    """Generate repeatable synthetic event counts; explicitly not a stats/significance test."""
    import random
    validate_spec(spec)
    if n < 20 or n > 10000:
        raise ValueError("n must be between 20 and 10000")
    rng = random.Random(seed)
    treatment_n = max(1, min(n - 1, round(n * spec.get("treatment_allocation_percent", 50) / 100)))
    control_n = n - treatment_n
    rates = spec.get("demo_conversion_rates", {"control": 0.12, "treatment": 0.18})
    for key in ("control", "treatment"):
        if key not in rates or isinstance(rates[key], bool) or not isinstance(rates[key], (int, float)) or not 0 <= rates[key] <= 1:
            raise ValueError("demo_conversion_rates must define control and treatment rates between 0 and 1")
    control = sum(rng.random() < rates["control"] for _ in range(control_n))
    treatment = sum(rng.random() < rates["treatment"] for _ in range(treatment_n))
    return {
        "mode": "SIMULATED — synthetic identities; no Flagsmith calls or real user data",
        "seed": seed,
        "metric": spec.get("event") or spec["metric"],
        "control": {"identities": control_n, "conversions": control, "rate": round(control / control_n, 4)},
        "treatment": {"identities": treatment_n, "conversions": treatment, "rate": round(treatment / treatment_n, 4)},
        "interpretation": "Illustrative counts only. This small synthetic run is not a significance test or a product result.",
    }


def live_config_status(env: dict[str, str] | None = None) -> dict[str, Any]:
    """Report whether optional live instrumentation is configured, without network calls."""
    import os
    env = os.environ if env is None else env
    required = ("FLAGSMITH_ENVIRONMENT_KEY",)
    missing = [key for key in required if not env.get(key)]
    return {
        "mode": "LIVE CONFIGURATION CHECK ONLY — no network requests or events sent",
        "ready": not missing and env.get("FLAGPILOT_ALLOW_LIVE_EVENTS") == "1",
        "required_missing": missing,
        "live_events_enabled": env.get("FLAGPILOT_ALLOW_LIVE_EVENTS") == "1",
        "safety": "This command never creates resources or sends events. Check provider pricing and obtain explicit owner approval before enabling live traffic.",
    }


def make_sdk_example(spec: dict[str, Any]) -> str:
    """Create a text-only SDK integration example; it is not executed by this package."""
    validate_spec(spec)
    event = spec.get("event") or spec["metric"]
    key = spec["feature_key"]
    return (
        "// Example only — install @flagsmith/flagsmith 12.4.0+ and configure a test environment.\n"
        "// Keep the environment key out of source control. This code is not run by FlagPilot.\n"
        "import flagsmith from '@flagsmith/flagsmith';\n\n"
        "await flagsmith.init({ environmentID: process.env.FLAGSMITH_ENVIRONMENT_KEY, enableEvents: true });\n"
        "await flagsmith.identify('approved-test-user');\n"
        f"const flag = flagsmith.getExperimentFlag('{key}'); // records exposure; call only when rendering this variant\n"
        "renderVariant(flag?.value);\n"
        f"flagsmith.trackEvent('{event}'); // only after the conversion, same identified test user\n"
        "await flagsmith.flushEvents();\n"
        "// Do not run against live users until pricing, consent, and owner approval are settled.\n"
    )

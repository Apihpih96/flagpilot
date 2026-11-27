"""Explicitly approved Flagsmith CLI resource setup.

No remote call occurs while building a plan. Applying is a separate command,
requires the exact plan digest, and is deliberately limited to a selected
Development environment. Tests inject a fake CLI runner; they never use credentials.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from dataclasses import dataclass
from typing import Any, Protocol


class CommandRunner(Protocol):
    def run(self, args: list[str], stdin: str | None = None) -> str: ...


@dataclass
class FlagsmithCLI:
    """Use the user's authenticated Flagsmith CLI; never read/print its credentials."""
    runner: CommandRunner | None = None

    def run(self, args: list[str], stdin: str | None = None) -> str:
        if self.runner:
            return self.runner.run(args, stdin)
        completed = subprocess.run(
            ["flagsmith", *args], input=stdin, text=True,
            capture_output=True, check=False,
        )
        if completed.returncode:
            # The config may contain an environment SDK key; avoid including its
            # raw value or full CLI error/path in the user's visible report.
            raise RuntimeError(f"Flagsmith CLI command failed (exit {completed.returncode}); inspect the CLI locally before retrying.")
        return completed.stdout


def _canonical_digest(body: dict[str, Any]) -> str:
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def build_remote_plan(spec: dict[str, Any], project: str, environment: str) -> dict[str, Any]:
    from .core import validate_spec
    validate_spec(spec)
    project = project.strip()
    if not project:
        raise ValueError("Supply the exact Flagsmith project name for the review plan")
    if environment != "Development":
        raise ValueError("This prototype only prepares a Development-environment plan")
    event = spec.get("event") or spec["metric"]
    allocation = spec.get("treatment_allocation_percent", 50)
    plan_body = {
        "mode": "REMOTE RESOURCE SETUP — not executed",
        "project": project,
        "environment": environment,
        "feature_scope": "Project-wide feature definition; experiment and metric are environment-scoped",
        "feature_key": spec["feature_key"],
        "feature_default_enabled": True,
        "control_value": spec["control_value"],
        "treatment": spec["variation"],
        "metric": {
            "name": spec["metric"], "aggregation": "occurrence",
            "direction": spec.get("metric_direction", "up"),
            "definition": {"version": 1, "event": event},
        },
        "experiment": {
            "name": spec["name"], "hypothesis": spec["hypothesis"],
            "metric_expected_direction": "increase" if spec.get("metric_direction", "up") == "up" else "decrease",
            "treatment_allocation_percent": allocation,
            "rollout_percentage": 100,
            "starts_automatically": False,
        },
        "operations": [
            "Verify selected Flagsmith CLI project and Development environment",
            "Check Development environment has a connected warehouse (read only)",
            "Create the feature and keyed treatment variant (project-wide definition)",
            "Create the event metric in Development",
            "Create a stopped experiment in Development; do not start it",
            "Show IDs and a concise result; do not send test traffic",
        ],
        "safety": [
            "No remote changes until apply is invoked with this exact approval digest.",
            "Only the exact selected Development environment is accepted.",
            "Feature definitions are project-wide and this new feature is created enabled by default; inspect the project before approval.",
            "Experiment start, SDK code edits, test traffic, Production, publish, and submit are excluded.",
            "No rollback or automatic retry after a partial failure; inspect state before any rerun.",
        ],
    }
    return {"approval_digest": _canonical_digest(plan_body), **plan_body}


def _json(text: str, what: str) -> Any:
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError) as exc:
        raise RuntimeError(f"Could not read {what} from Flagsmith CLI JSON output; no further changes attempted.") from exc


def _selected_context(cli: FlagsmithCLI, plan: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    data = _json(cli.run(["config", "--json"]), "selected project/environment")
    project = data.get("project", {})
    env = data.get("environment", {})
    project_name = project.get("name") or str(project.get("value", ""))
    env_name = env.get("name") or ""
    env_key = str(env.get("value") or "")
    if project_name != plan["project"]:
        raise RuntimeError("Selected Flagsmith project does not match the reviewed plan; no remote changes made.")
    if env_name != "Development" or plan.get("environment") != "Development" or not env_key:
        raise RuntimeError("Selected CLI environment is not the reviewed Development environment; no remote changes made.")
    return env_key, {"project": project_name, "environment": env_name}


def _api(cli: FlagsmithCLI, path: str, *, method: str = "GET", body: dict[str, Any] | None = None) -> Any:
    args = ["api", path, "--json"]
    stdin = None
    if body is not None:
        args.extend(["-X", method, "--input", "-"])
        stdin = json.dumps(body, separators=(",", ":"), ensure_ascii=False)
    elif method != "GET":
        args.extend(["-X", method])
    return _json(cli.run(args, stdin), f"{method} API response")


def _items(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        for key in ("results", "data", "items"):
            if isinstance(value.get(key), list):
                return value[key]
    return []


def _resource_id(value: Any, label: str) -> int:
    if isinstance(value, dict):
        candidate = value.get("id")
        if isinstance(candidate, int) and candidate > 0:
            return candidate
    raise RuntimeError(f"Flagsmith did not return a usable {label} ID; stop and inspect the dashboard before retrying.")


def apply_remote_plan(plan: dict[str, Any], approval: str, cli: FlagsmithCLI | None = None) -> dict[str, Any]:
    cli = cli or FlagsmithCLI()
    body = {key: value for key, value in plan.items() if key != "approval_digest"}
    expected = _canonical_digest(body)
    if plan.get("approval_digest") != expected or approval != expected:
        raise PermissionError("Approval digest does not match this exact plan; no remote changes made.")
    if plan.get("environment") != "Development":
        raise PermissionError("Only Development plans can be applied by this prototype.")

    # Gate execution on the exact account context and a connected warehouse.
    env_key, target = _selected_context(cli, plan)
    warehouse = _api(cli, f"/api/v1/environments/{env_key}/warehouse-connections/")
    if not _items(warehouse):
        raise RuntimeError("Development has no connected warehouse; no remote changes made. Connect one in Flagsmith, then make a fresh plan.")

    # Avoid duplicate feature creation; an existing feature requires a fresh human review.
    feature_rows = _items(_json(cli.run(["feature", "list", "--json"]), "project features"))
    key = plan["feature_key"]
    if any(isinstance(row, dict) and row.get("name") == key for row in feature_rows):
        raise RuntimeError("That feature already exists in the project; no changes made. Inspect it and prepare a new plan rather than rerunning this one.")

    completed: list[str] = []
    stage = "feature creation"
    try:
        feature_text = cli.run([
            "feature", "create", key, "--value", str(plan["control_value"]),
            "--enabled", "--json",
        ])
        feature = _json(feature_text, "created feature")
        feature_id = _resource_id(feature, "feature")
        completed.append("created project feature")

        stage = "keyed variant creation"
        cli.run([
            "feature", "variant", "add", key,
            "--value", str(plan["treatment"]["value"]),
            "--key", str(plan["treatment"]["key"]), "--weight", "0",
        ])
        completed.append("added keyed treatment variant")
        stage = "feature verification"
        feature_check = _json(cli.run(["feature", "get", key, "--json"]), "feature verification")
        variants = feature_check.get("variants", []) if isinstance(feature_check, dict) else []
        selected_variant = next((v for v in variants if isinstance(v, dict) and v.get("key") == plan["treatment"]["key"]), None)
        variant_id = _resource_id(selected_variant, "keyed variant")

        metric_payload = plan["metric"]
        stage = "Development metric creation"
        metric = _api(cli, f"/api/v1/environments/{env_key}/experiment-metrics/", method="POST", body=metric_payload)
        metric_id = _resource_id(metric, "metric")
        completed.append("created Development metric")

        experiment = {
            "feature": feature_id,
            "name": plan["experiment"]["name"],
            "hypothesis": plan["experiment"]["hypothesis"],
            "metrics": [{"metric": metric_id, "expected_direction": plan["experiment"]["metric_expected_direction"]}],
            "experiment_rollout": {
                "enabled": True,
                "rollout_percentage": 100,
                "feature_state_value": {"type": "string", "value": plan["control_value"]},
                "multivariate_feature_state_values": [{
                    "multivariate_feature_option": variant_id,
                    "percentage_allocation": plan["experiment"]["treatment_allocation_percent"],
                }],
            },
        }
        stage = "Development experiment creation"
        created_exp = _api(cli, f"/api/v1/environments/{env_key}/experiments/", method="POST", body=experiment)
        experiment_id = _resource_id(created_exp, "experiment")
        completed.append("created Development experiment (not started)")
    except Exception as exc:
        done = ", ".join(completed) if completed else "none"
        raise RuntimeError(f"Stopped during {stage}; earlier completed steps: {done}. The current write may have applied; inspect Flagsmith before retrying. No rollback or automatic retry was attempted. Details: {exc}") from exc

    return {
        "status": "created_not_started",
        "target": target,
        "feature_id": feature_id,
        "variant_id": variant_id,
        "metric_id": metric_id,
        "experiment_id": experiment_id,
        "message": "Resources created in Development; experiment was not started and no SDK events were sent.",
    }

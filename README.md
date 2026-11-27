# FlagPilot — review-gated Flagsmith experiment planner

FlagPilot helps a developer turn a small A/B-test brief into a reviewable Flagsmith plan. Its default walkthrough uses deterministic synthetic counts only. A separate, explicit browser-SDK test is available in `index.html`; it is not invoked by the walkthrough and requires a Development client-side environment key plus an affirmative confirmation.

## Current verified scope

- `validate`: validate the brief's required fields and safety constraints.
- `plan`: output a Flagsmith feature/metric/experiment proposal plus digest for human review.
- `demo`: produce an explicitly SIMULATED result from synthetic identities.
- `live-check`: inspect local environment-variable presence only; it makes no network calls and never sends data.
- `sdk-example`: print the guarded SDK instrumentation example; it is illustrative and is not invoked by the CLI.
- `remote-plan`: create a no-network plan bound to an exact project name and the Development environment, with a digest for review.
- `remote-apply`: a separate, explicit write path through the authenticated Flagsmith CLI. It requires the exact digest, rechecks the selected project/environment, checks for a Development warehouse, refuses an existing feature, then creates an enabled-by-default project feature + keyed variant and Development metric + stopped experiment. It never starts the experiment or sends SDK traffic. A partial failure stops; inspect Flagsmith before any retry.

The default commands remain offline. `remote-apply` is the only resource-writing CLI path. The standalone browser page has an optional SDK path that can send one exposure and, only after a separate click, one synthetic conversion to the selected Flagsmith environment. The page cannot verify that the supplied key is for Development, so check the key and the Production-off state in Flagsmith first. The current `Checkout CTA copy test` (#360) was verified Running in Development at 100% rollout with a 50/50 control/reassuring split. A later synthetic run recorded one identity in reassuring, one exposure, and one conversion; the relevant Production flags remained off.

## Run locally

Requires Python 3.10+; core commands have no runtime dependency.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
flagpilot validate examples/checkout.json
flagpilot plan examples/checkout.json --out review-plan.json
flagpilot demo examples/checkout.json --users 300 --seed 17
flagpilot live-check examples/checkout.json
flagpilot sdk-example examples/checkout.json
python -m unittest discover -s tests -v
```

Without installation, use `PYTHONPATH=src python -m flagpilot.cli COMMAND ...`.


## Optional review-gated Flagsmith CLI setup

This path uses the official Flagsmith CLI v2+ and the documented experiment API endpoints. It is separate from the no-network simulation and has not been run against a Flagsmith account in this project update. Start with a disposable/sandbox project if you later choose to apply it: the feature definition is project-wide, while the metric and experiment are scoped to the selected Development environment.

1. Install/use Flagsmith CLI v2+ and authenticate it yourself (`flagsmith login`); list/select the exact project and Development environment (`flagsmith project list`, `flagsmith environment list --project ...`, then `flagsmith init --project ... --environment ...`) so the CLI has their names cached. Do not put an admin API key, environment key, `flagsmith.env`, or other credentials in this repository or chat.
2. Prepare a proposal locally. Replace the sample project name with the exact display name shown by your CLI:

   ```sh
   PYTHONPATH=src python -m flagpilot.cli remote-plan examples/checkout.json --project "YOUR SANDBOX PROJECT" --environment Development --out flagsmith-remote-plan.json
   ```

3. Read the entire JSON plan and its safety notes. Its digest covers the project, Development target and proposed payload. Applying is an explicit separate command; without the same digest it refuses before contacting the CLI:

   ```sh
   PYTHONPATH=src python -m flagpilot.cli remote-apply flagsmith-remote-plan.json --approve DIGEST_FROM_PLAN
   ```

   The apply path checks the CLI context matches that exact project and Development, confirms a warehouse exists, and stops if the feature key already exists. If it succeeds, it prints resource IDs. It does not start the experiment, edit app instrumentation, send synthetic traffic, touch Production, publish, or submit. Feature definitions are project-wide; review that implication before approval. If a step errors after an earlier creation, it stops without rollback or retry—inspect the account before proceeding.

The CLI integration tests use a fake CLI only; no live CLI call or `remote-apply` was run for this update. Separately, the live MCP approval demo below was created in the connected Flagsmith project after you approved the exact setup in chat. The wrapper never prints CLI credentials or raw API responses.

## Sample experiment brief

`examples/checkout.json` proposes comparing “Start your review” with “Review in 2 minutes” and observing `review_started`. Any demo conversion rates are synthetic illustration settings. This is not product research or a statistically powered experiment.

## Optional Development SDK test

The phone/browser page (`index.html`) has a separate live test panel for the currently running Development experiment #360. Its default state remains offline and simulated. No key is saved, and the SDK is dynamically loaded only after the person checks the confirmation box and chooses “Run synthetic exposure test.” The required conversion event has a second, separately clicked button so a conversion is never sent automatically. The page permits one exposure and one conversion attempt per page session; if a request errors or times out, check Flagsmith results before any retry because the event may already have arrived.

The Flagsmith Development experiment `Checkout CTA copy test` (#360) was checked on 2026-11-21, using feature `checkout_button_copy`, metric event `review_started`, and synthetic identity `fp_synth_checkout_001`. Before the synthetic test, the experiment was Running at 100% rollout with a 50/50 control/reassuring split. After the test, the dashboard showed one enrolled synthetic user in reassuring, one exposure, and one `review_started` conversion (reassuring 1, control 0). The exposure comes from `getExperimentFlag()` when the variation is requested; the conversion action sends the exact case-sensitive metric event and flushes the SDK buffer. The page does not create or edit Flagsmith resources or start experiments. It cannot identify an environment from a pasted key: use only the Development client-side key, and verify Production remains disabled in Flagsmith before and after testing. Never use real identities or a Production key. One synthetic identity does not establish statistical significance or a winning variation.

Flagsmith support confirmed the managed warehouse is included in the Free plan for up to 100,000 experiment users and that using Experiments does not start a paid plan. The account’s last checked Free API usage was 0/50,000 requests. A prior synthetic SDK smoke test used the earlier feature/event `flagpilot_checkout_experiment`/`flagpilot_demo_conversion` and recorded one Express exposure and a conversion. That historical capture does not test the current #360 configuration; it validates event instrumentation only, not a meaningful A/B result. Do not infer statistical significance from it.

The CLI `live-check` and `sdk-example` commands remain offline helpers; `remote-plan` is also offline. Only `remote-apply` is a gated remote write path. For details, see [Flagsmith’s experiment setup guide](https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent) and [CLI reference](https://docs.flagsmith.com/integrating-with-flagsmith/CLI).

## Live MCP approval demo (2026-11-25)

After your explicit approval in chat, the connected Flagsmith MCP created the multivariate feature `flagpilot_mcp_approval_demo` and Development experiment #428. Its control is “Start your review”; its `reassuring` option is “Review in 2 minutes”; it reuses the existing `review_started` metric. A fresh read-only UI check on 2026-11-26 showed the experiment as Draft, with 0% rollout (Control 100%, `reassuring` 0%) and no exposure counts or computed results visible. No test traffic was sent. The existing recording’s setup frame uses the earlier “Created — not started” label; it predates this refreshed UI wording. The feature is disabled in Development and Production. The feature definition is project-wide, so it exists in both environments; do not imply that the feature is Development-only. The experiment and metric are environment-scoped.

This is evidence of one human-approved MCP setup flow, not a running A/B test, result, or customer-impact claim. The separate existing #360 test remains the only cited synthetic instrumentation evidence. The MCP-created setup is distinct from the CLI path, whose live apply has not been run. For a concise screen-recording flow, see `DEMO_README.md`.

## Hackathon framing

Track: AI Agents and Feature Flags. Truthful claim: the project includes a reviewable local workflow; a separate, human-approved Flagsmith MCP setup created Development experiment #428, which the 2026-11-26 UI check showed as Draft at 0% rollout (Control 100%, `reassuring` 0%); and an optional Development SDK test recorded one synthetic exposure and one conversion for existing experiment #360. The #428 setup has not started and no traffic was sent; no event data or computed results were visible in its detail view on Nov 26. The existing video shows its earlier “Created — not started” wording. The #360 capture validates instrumentation only—not real-user impact, statistical significance, or an A/B winner. The CLI setup remains fake-tested; its live apply was not run. The optional browser SDK integration is separate from both resource-setup paths. Do not publish or submit without owner approval.

## Phone-browser demo

For a no-install, offline walkthrough, unzip the bundle and open [`index.html`](index.html) in a phone browser. The three-step walkthrough shows the brief, a human review/approval gate, and fixed synthetic results; those buttons stay local. A separate Development SDK panel is opt-in and sends events only after key entry, explicit confirmation, and button taps; it uses a synthetic identity and never edits Flagsmith resources. See [`DEMO_README.md`](DEMO_README.md) for the short run instructions and scope.

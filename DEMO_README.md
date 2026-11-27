# FlagPilot phone-browser demo

Open `index.html` directly in a phone browser (or unzip the bundle and tap `index.html`). No install, account, credentials, or internet connection is needed. On Android, choose Chrome or another browser if prompted.

The demo has three offline steps: inspect the A/B-test brief, review the proposed flag/metric and approve a simulated run, then see fixed synthetic results. The walkthrough approval button only changes local page state. It does not contact Flagsmith or send events. Below it is a separate optional live test panel that dynamically loads the Flagsmith browser SDK only after you supply a Development client-side key, confirm it is Development, and click the test button. It targets the running Development experiment #360 (`checkout_button_copy`, metric `review_started`) and uses only synthetic identity `fp_synth_checkout_001`; the conversion event is a second, separate click. On 2026-11-21, the dashboard confirmed one enrolled synthetic identity in `reassuring`, one exposure, and one `review_started` conversion (reassuring 1, control 0). The experiment remains in data collection; one synthetic user is not evidence of a winning variation. The relevant Production flags remained off after the test. The page cannot verify the key’s environment.

Follow-up on 2026-11-22: the local walkthrough displayed A 42/300 (14.0%) and B 51/300 (17.0%), explicitly as invented simulated output. The SDK panel reported a synthetic exposure for `fp_synth_checkout_001` with “Review in 2 minutes,” then reported a synthetic `review_started` conversion sent. The last read-only Flagsmith result available afterward was still timestamped 2026-11-20 20:58:12 UTC and showed only the earlier one exposure/one conversion; it did not verify this later send. Do not present the simulated chart as real data or claim the later send appears in Flagsmith until refreshed results show it.

The offline walkthrough needs no network. The optional SDK test needs internet and is not run automatically; it does not create or edit Flagsmith resources. The key is not saved in browser storage or the project files. The page allows only one exposure and one conversion attempt per page session; if an attempt errors or times out, check the Development results before any retry. The command-line tool and tests remain in the project. To run the tests from the project folder: `PYTHONPATH=src python -m unittest discover -s tests -v`.



## Live MCP approval flow (2026-11-25)

For a truthful live setup segment, show the approval prompt first, then the Flagsmith project:

1. In the Development environment, show `flagpilot_mcp_approval_demo` with the feature state disabled. Its project-wide definition also exists in Production, where it is disabled too.
2. Show experiment #428, `FlagPilot MCP approval demo`: status `Draft`, rollout 0% (Control 100%, `reassuring` 0%); no exposure counts or computed results were visible in the Nov 26 detail view. It uses the existing `review_started` metric and the “Start your review” / “Review in 2 minutes” values.
3. Explain that the change was made through the connected Flagsmith MCP only after the review approval. The experiment has not started and no SDK events or test traffic were sent. The Nov 26 detail view showed no exposure counts or computed results. The existing recording shows the earlier “Created — not started” label; the current detail view says Draft. Do not describe it as a running test or an observed result.
4. Keep this separate from the existing #360 synthetic SDK smoke test and from the fake-CLI unit tests. Do not show keys or credentials.

## Flagsmith CLI setup path (optional)

The phone walkthrough itself remains fully local. The Python CLI now has a separate `remote-plan` command that produces a no-network, digest-bound proposal and `remote-apply` that requires the exact digest and the user's authenticated Flagsmith CLI context. It is limited to an explicitly selected Development environment; the feature definition is project-wide. It checks for a connected warehouse and stops on an existing feature. It creates an enabled-by-default feature, a keyed variant, metric, and stopped experiment only after the explicit digest approval. It never starts the experiment or sends SDK events.

This path was unit-tested with a fake CLI only; no remote requests or changes were made for this update. See `README.md` for the exact command sequence and important scope notes.

# FlagPilot — Toggle Wars entry draft

Status: ready for Apih’s review; not submitted or published.

## Track

AI Agents and Feature Flags (Track 02).

## Copy-ready description

FlagPilot turns a short A/B-test brief into a reviewable feature-flag, metric, and experiment plan. Its phone-first walkthrough runs offline with fixed synthetic values and does not contact Flagsmith. Separately, after explicit approval, a Flagsmith MCP setup created the `flagpilot_mcp_approval_demo` feature and Development experiment #428. A read-only Flagsmith UI check on Nov 26, 2026 showed the experiment as Draft at 0% rollout (Control 100%, `reassuring` 0%), using `review_started`; no exposures or computed results were visible. No traffic was sent. This demonstrates a human-approved setup, not a running experiment or measured lift. A separate Development experiment (#360) recorded one synthetic exposure and one `review_started` conversion on Nov 21; that smoke test validates instrumentation only, not real-user behavior or statistical evidence. The CLI remote-apply path was tested with mocked responses only; it has not been applied to the live account.

## Verified build and demo

- All 19 unit tests pass; the example brief validates and the local synthetic demo runs offline.
- The final video is 119.534 seconds (1:59.5), 1920×1080 with audio, and decodes cleanly through the end.
- The demo shows the offline plan and human-review gate, clearly labeled synthetic output, the separate one-identity #360 instrumentation check, and the approved #428 setup. Its setup frame says “Created — not started”; a fresh Nov 26 UI check now labels #428 Draft at 0%, with no exposure counts or computed results visible.

## Submission readiness

The [official rules](https://www.wemakedevs.org/hackathons/flagsmith/rules) require a public GitHub repository, a README with setup steps and Flagsmith usage, and a short demo video. The README and video are prepared locally, but I could not find a FlagPilot/Flagsmith repository under the connected GitHub account. No source has been published and no entry has been submitted.

The AI Agents and Feature Flags track looks for a CLI, API, or MCP integration, useful time savings, human approval, and clear output. The current evidence supports the review-gated setup and demo; it does not show a live CLI apply or a measured experiment result.

Submissions close Nov 29, 2026 at 8:00 p.m. IST (10:30 p.m. MYT / 9:30 a.m. ET).

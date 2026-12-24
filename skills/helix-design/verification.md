# Final verification of the selected site

Verify the exact build the developer chose after design fixes. Inspect the project's scripts, CI and browser tooling. Use the existing package manager and test runner. Run the relevant build, lint, type and test commands that the project defines. Serve the production build locally when supported and record when a check can only run against the dev server.

Reuse existing browser tests. If a check below is missing, add the smallest runnable assertion using the project's browser runner or the browser automation already available in the session. Keep project tests with the existing suite and make any session-only checks repeatable with the route, assertions and run instructions. Use fixtures or mocked effects and a local or test environment for actions that submit data, send messages or charge money.

| Check | What to execute |
| --- | --- |
| Smoke | Open each changed route and assert it renders its key content. Collect uncaught browser errors and failed same-origin requests for required assets. |
| Main flow | Run the brief's primary task and assert its visible outcome. Test a relevant failure or empty state when the flow has one. Exercise the primary flow on desktop and mobile. |
| Responsive layout | Use 1440×900 and 390×844, plus a narrower viewport when the audience or brief needs it. Assert no page-wide horizontal overflow and verify that the primary action is reachable. Capture first-view and full-page screenshots for visual inspection. |
| Accessibility | Exercise the main path with keyboard input and assert the expected focus and outcomes. Run the project's automated accessibility checker if available. Review focus visibility, reading order, labels, contrast and zoom against [floor.md](floor.md), including manual checks where needed. |
| Reduced motion | If motion is present, emulate reduced motion and assert the intended static or reduced behavior while the primary action still works. |
| Performance | Use available measurement tools on the main page and compare measured values with the brief or project budgets. If no budget exists, report the measurement with its conditions. |

Rerun checks affected by any fix, including visual and convergence changes. If a fix changes an approved decision, follow [collaboration.md](collaboration.md) and verify the resulting selection. Review the final screenshots for visual hierarchy, content fidelity and generic patterns. Mark any unavailable check as skipped with its reason and any requirement still needing a human as manual review. Never infer a pass from a screenshot, code review or missing tooling.

Report the build or preview tested, the commands or reproducible browser steps, pass/fail/skip per check, evidence links where available, and remaining issues. State whether the primary flow and quality requirements are verified before calling the site ready.

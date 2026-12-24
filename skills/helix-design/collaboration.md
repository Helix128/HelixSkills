# Developer interview and A/B decisions

Treat the developer or person directing the site as the decision maker. Read the brief, existing site, design tokens and available assets before asking for information.

## Interview before styling

Ask only what can change the design, scope or verification. Start with up to three relevant questions in one batch. Follow up when an answer changes the options or leaves a blocking gap.

- **Goal and audience.** Who arrives, on which device, and what should they understand or do first? What observable result counts as success?
- **Content and identity.** What real copy, images, product evidence or source data can we use? What should the design feel like? Ask what to take from a reference or what to avoid.
- **Constraints.** What stack, existing components, deployment target, browser support or performance budget affects the build? Which routes and states are in scope? Is there a test environment and safe data for the primary flow?

Turn meaningful unknown preferences into two concrete alternatives when both are viable. Ask open questions for facts and missing assets. Record hard requirements, open decisions and any assumptions you can safely make. Resolve blocking gaps before work that depends on the answer.

## Compare two options at each meaningful checkpoint

| Checkpoint | Show | Ask the developer to choose |
| --- | --- | --- |
| Direction | Two small prototypes of the first viewport using the same content, owned asset and main action. Compare genuinely different compositions or visual directions within the brief. | Which gives the project the right character and makes its purpose clearer? |
| Primary flow | Two previews of the key sequence with the same task and data. Compare a choice such as navigation, action placement or how information is revealed. Show success and relevant edge states. | Which makes the intended action easier for this audience? |
| Polish | Two versions of one meaningful remaining detail, such as a signature interaction, image treatment or section transition. | Which adds character while preserving usability and the budget? |

Show A and B side by side when possible. Give both the same preview fidelity, desktop and mobile viewports (1440×900 and 390×844 by default), and equivalent interaction states. Use runnable previews when the decision depends on interaction or motion. When the tools cannot render, show comparable sketches or describe both treatments and label the comparison provisional.

State the decision and one tradeoff per option in plain language. Ask for A or B, and accept a request to revise both. Use the chosen option as the baseline for later comparisons. Compare one decision at a time unless closely related decisions can be reviewed together. If a revision materially changes an approved decision, including during critique or verification, show the approved and revised versions and ask for a new choice.

Keep explicit brand and style decisions fixed. Use the relevant checkpoints for a scoped change and record why any checkpoint did not apply. For a full build, use all three when each has a meaningful open decision. Skip choices the developer has already made. When the developer explicitly delegates a decision, choose against the brief and record the reason.

Wait for a required choice before committing dependent work to a variant. While waiting, continue independent work where useful. In a noninteractive run without delegation, label any preview or reversible draft provisional and report the open decision. Report each applicable decision, the selected option and why it was chosen. These comparisons capture developer preference. The separate blind evaluation in [evals/rubric.md](evals/rubric.md) compares skills.

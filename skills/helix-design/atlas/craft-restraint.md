# Atlas: craft-restraint

Axis: quiet quality: interaction detail, speed, few decisions made well.
Labels: [S] sourced, [U] unverified, [I] inference.

## When to use
- Tools, dashboards, dev and productivity products, long-lived brands, anything used daily. [I]
- You have time to polish states, easing and edge cases.
## When not to use
- When "restraint" is an excuse for blandness: calm minimal beige and the B&O student critique ("bland") show it can become a default. [S/U, T001/T004]
- Brand moments that need a loud owned idea; combine with product-geometry instead. [I]

## References
1. Rauno Freiberg. [S, site and interview]
   - Take: "Make it fast." "Make it timeless."; craft lives in small interaction details; build in the native medium; spare imperative copy.
   - Do not copy: his terse site style as a template.
2. Emil Kowalski. [S]
   - Take: "You Don't Need Animations"; motion only with a reason; opinionated defaults (Sonner, Vaul); taste as a writing topic. Skill pack: ease-out on enter, review and remove animations. [S, T003]
   - Do not copy: Sonner/Vaul visuals as your own look.
3. Josh Comeau / Paco Coursey / Dieter Rams. [S]
   - Comeau: modern CSS over JS; linear() springs with a Bezier fallback. Playful voice is his, not a template.
   - Paco: tiny composable tools; performance as design.
   - Rams: "as little design as possible"; "Nothing must be arbitrary or left to chance."

## Core rules
1. Every element needs a reason; remove what has none. [S, Rams]
2. Routine UI motion 100-300 ms, transform and opacity only; 600 ms routine animation is a listed tell. [S, T004 tells]
3. One orchestrated page-load moment instead of fade-up on every section. [S]
4. Springs via linear(): about 50 points looks convincing, 11 looks robotic; about 1.3 kB gzip for three large springs; wrap in @supports with a Bezier variable and a reduced-motion guard. [S, Comeau via T007]
5. Design every state: hover, focus, active, empty, error, loading. [S, tells list]
6. Choose type for a stated reason, 2 families max, sentence case. [S/I: "choose for a stated reason" is sourced; the 2-family cap is inference]
7. Speed is a design feature: budget it like a colour. [S, Rauno values; budget = I]

## Failure modes
- Blandness: default Inter, grey, rounded cards, "clean". Restraint without a decision is the AI default. [S, T001]
- Motion cargo cult: copying Emil's easing curves everywhere, bounce on all controls. [I]
- Polish before structure: nailing hover states on a weak hierarchy. [I]
- Inherited minimalism: beige plus serif plus hairlines is already a recognised tell; slop is about frequency. [S, T006]
- Opinionated defaults imported unchanged (Sonner-style toasts in every product), so outputs converge. [I]

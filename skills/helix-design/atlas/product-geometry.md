# Atlas: product-geometry

Axis: visuals derived from the product's own shapes, numerals, primitives or rules, not from a style.
Labels: [S] sourced in research artifacts, [U] unverified, [I] inference. Visuals were not screenshot-checked.

## When to use
- The product has a real asset to mine: UI primitives, data/numerals, hardware, a rule system.
- You want an identity ownable by this product alone. [I]
## When not to use
- Nothing ownable exists yet (no shapes, no rules). Then decide the asset first; do not borrow one. [I, from T001 pattern 1]
- Generic content sites where neutrality serves users (Airbnb Cereal chose "adaptability over distinctiveness"). [S]

## References
1. Rivian (Pentagram case study). [S, secondary]
   - Take: custom face adapted from Soehne began as dashboard numerals; the zero echoes the headlight oval; rounder apertures; a monospace speedometer cut. Numerals first when numbers matter.
   - Do not copy: the face (licensed, modified under full licence). The name "Adventure" is unsupported. [S/U]
2. Figma Config 2024 identity. [S, primary blog]
   - Take: toolbar primitives (rectangle, circle, polygon) as supergraphics; Apercu Mono as small structural mono; six palettes as variables; motion principles Shift, Transform, Amplify, Activate as "a motion library of interchangeable parts".
   - Do not copy: the primitives themselves; they belong to Figma's product.
3. Teenage Engineering (SFMOMA interview). [S, primary-ish]
   - Take: self-imposed rules ("I stick to rules ... then I can become free again"); fixed shape-colour meaning (triangle yellow, square blue, circle red); a 40-colour RAL scale.
   - Do not copy: lowercase-everything without reason; it hurts long-text reading. [S]
- Also usable: Linear themes from three variables (base, accent, contrast) in LCH. [S] Do not copy the dark purple "Linear look", the most-cloned SaaS aesthetic. [S]

## Core rules (web translation)
1. Name the owned asset in one sentence before any styling: a shape set, a numeral style, a rule table. [I]
2. Turn it into tokens: a small shape set, 3 colour variables (base, accent, contrast) in OKLCH as the Linear pattern suggests. [S pattern, number = Linear's three inputs]
3. Give each shape or colour one fixed meaning and never reuse it decoratively (TE rule). [S]
4. Use the primitives as layout and motion units: reuse the same shapes for icons, dividers, loaders, hover states. [I from Config]
5. If numbers matter (dashboards, pricing, specs), design the numerals first: tabular figures, a mono or custom cut. [S principle, Rivian; tabular-figure CSS = I]
6. Write the rule down (one table in the design notes) so later screens obey it. [I]

## Failure modes
- Borrowed asset: copying Config blobs or Nothing's red dot gives cosplay. [S, T001]
- Decorative geometry: shapes scattered as background confetti with no meaning; reads as stock "abstract shapes" and is an AI tell. [I]
- Rule drift: rule exists, but later sections ignore it, so the system looks generic. [I]
- Asset you cannot ship: a custom typeface or hardware photo is assumed; substitute honestly or choose another asset. [S, T001 says assets cannot be reproduced]
- Dark-purple-LCH default sneaks back as the "systematic colour" answer; it is the most cloned look. [S]

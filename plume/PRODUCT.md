# Plume

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Static HTML and CSS, with local artwork. Open [index.html](index.html) directly or serve this directory from any static host. No build, network connection, accounts or extensions are needed.

## Users

The example assumes a visitor who wants to inspect a digital print on a phone or desktop and a designer who wants to see how the same artwork can support different compositions.

## Product Purpose

The visitor can move from the complete print to details of the fins and scales without leaving the page. The captions identify what to look for in each crop.

## Evidence on Hand

The fish is an original, AI-generated illustration of a betta. Its imagined anatomy and colors are for an art study. The lettering and emblem are drawn directly in the source.

## Design decision

In the first wide layout the fish covered most of the U and M. Shrinking the fish weakened the curve from the silver head to the tip of the tail. Instead, the final print repeats those two letter paths in front of the fins. The fish passes over the foot of the L and the stem of the E. On a tall phone, rotating the fish gives the tail room to open below the title.

The controls use the same pearl ink as the title on deep blue, a measured contrast of 11.6 to 1 against the solid background. The fin and scale details enlarge the same [transparent artwork](betta.webp). The title clears the print to leave the selected texture visible.

## Try it

1. Open [index.html](index.html) in a browser with CSS `:has()` support. For deployment copy that file, [style.css](style.css) and [betta.webp](betta.webp) together.
2. Compare **Full print** with the [desktop](desktop.png) and [phone](phone.png) renders. The whole fish should fit, including the lower jaw and the thin trailing fin.
3. Tab to the view selector and use the arrow keys. **Fins** shows the rippled red edge, **Scales** shows silver and blue, and **Full print** restores the lettering. Each selection changes the caption. With reduced motion enabled, the view changes immediately.

The screenshots come from Chromium at 1440 × 900 and 390 × 844 CSS pixels. Capture the initial view at those sizes and 100% zoom to compare. System fonts may change the captions slightly.

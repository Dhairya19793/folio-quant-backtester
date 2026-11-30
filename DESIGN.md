---
version: alpha
colors:
  background: '#0b141a'
  surface: '#13232a'
  text: '#ecf1ec'
  muted: '#b2c2c0'
  accent: '#dcbf8b'
  comparison: '#91cbd0'
typography:
  display:
    fontFamily: 'Georgia, serif'
  body:
    fontFamily: 'system-ui, sans-serif'
  data:
    fontFamily: 'ui-monospace, monospace'
rounded:
  small: '5px'
  panel: '12px'
spacing:
  standard: '20px'
---

## Overview
An independent research desk for a student or analyst evaluating a trading hypothesis. The interface should feel like a well-kept field notebook with the legibility of a market terminal. It is a product workspace, not a marketing page. The signature is the large equity chart with a fine-grid plotting field and two restrained lines.

## Colors
Deep blue-green backgrounds establish the workspace. Warm brass identifies the strategy; soft cyan denotes buy-and-hold. Text is off-white with muted secondary labels. Status colors must be accompanied by text. Runtime tokens are defined once as CSS custom properties in `web/style.css` and mirror the frontmatter.

## Typography
Georgia carries section headings; system sans is for controls and explanations; a monospace face is reserved for figures, labels and dates. Use clear size and whitespace rather than decorative lettering.

## Layout
A compact header leads to an introductory title, then a left configuration rail and right research results. At narrow widths the rail stacks above results. Native date and select controls retain platform popup behavior. Results and assumptions remain visible without hover.

## Elevation & Depth
Panels use borders and slightly lighter surfaces; avoid drop shadows. Chart grids are subordinate to the data.

## Shapes
Use 12px panel radii, 5px controls, and strong rectangular proportions.

## Components
One shared style vocabulary for fields, buttons, data blocks, tables and status messages. Preserve controls during pending and error states; explain recovery inline. Native form semantics, keyboard focus, reduced motion, and global scrollbar colors are required.

## Do's and Don'ts
Do state the simulation's timing, costs, and limits. Do not imply that a historical result predicts a future return. Do not present fabricated data as live market prices.

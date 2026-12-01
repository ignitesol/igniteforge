# DESIGN.md Alpha Format Reference

> Adapted by Ignite Solutions India Pvt. Ltd. for IgniteForge. See the parent
> skill's `NOTICE.md` and `LICENSE.txt` for attribution and license terms.

Use this reference for the stable core of the Google Labs `DESIGN.md` alpha format. The upstream specification remains authoritative and may evolve.

Source: <https://github.com/google-labs-code/design.md/blob/main/docs/spec.md>

## File shape

A `DESIGN.md` file has:

1. Optional YAML frontmatter containing exact, machine-readable design tokens.
2. A Markdown body containing human-readable rationale and application guidance.

Tokens are normative. Prose explains their purpose and correct usage. When they conflict, fix the document rather than leaving two sources of truth.

## Supported core token groups

```yaml
version: alpha
name: Product design system
description: Optional short description
colors:
  primary: "#1A1C1E"
typography:
  body-md:
    fontFamily: Public Sans
    fontSize: 16px
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: 0em
rounded:
  md: 8px
spacing:
  md: 16px
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    rounded: "{rounded.md}"
    padding: 12px
```

- Valid dimension units are `px`, `em`, and `rem`.
- Color values use valid CSS color strings; hex is the simplest broadly supported default.
- Token references use braces around a path, for example `{colors.primary}`.
- Component variants may use related keys such as `button-primary-hover` and `button-primary-active`.
- Unknown token names and sections may be preserved, but consumers can vary while the specification is alpha.

## Standard Markdown section order

Use relevant sections in this order:

1. `## Overview` or `## Brand & Style`
2. `## Colors`
3. `## Typography`
4. `## Layout` or `## Layout & Spacing`
5. `## Elevation & Depth` or `## Elevation`
6. `## Shapes`
7. `## Components`
8. `## Do's and Don'ts`

Sections may be omitted when irrelevant. Keep responsive, interaction-state, and accessibility guidance inside the closest standard section when possible to maximize compatibility across consumers.

## Validation checklist

- YAML begins and ends with a line containing exactly `---`.
- YAML parses without duplicate keys.
- Token references resolve and do not form cycles.
- Dimensions include supported units where a unit is required.
- Component tokens describe stable shared patterns rather than feature-specific layouts.
- Markdown headings are not duplicated and follow the standard order.
- Prose and tokens agree on exact values and intended usage.

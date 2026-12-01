---
version: alpha
name: <design-system-name>
description: <short-purpose-and-scope>
colors:
  primary: "<css-color>"
typography:
  body-md:
    fontFamily: <font-family>
    fontSize: 16px
    fontWeight: 400
    lineHeight: 1.5
rounded:
  md: 8px
spacing:
  md: 16px
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    typography: "{typography.body-md}"
    rounded: "{rounded.md}"
---

# <Product> Design System

## Overview

- <Describe the product's visual character, audience, and intended feeling.>
- <State which applications or surfaces this system governs.>

## Colors

- **Primary (`<value>`):** <Explain where this color should and should not be used.>
- **Semantic colors:** <Describe verified success, warning, error, and information usage.>

## Typography

- **Body:** <Describe the default family, size, weight, line height, and use.>
- **Headings and labels:** <Describe the verified hierarchy and naming.>

## Layout

- <Describe the grid, content width, spacing rhythm, breakpoints, and responsive priorities.>

## Elevation & Depth

- <Describe how borders, surface colors, or shadows communicate hierarchy.>

## Shapes

- <Describe corner-radius rules and any deliberate shape language.>

## Components

- **Buttons:** <Describe variants, sizing, and hover, focus, active, disabled, and loading states.>
- **Inputs:** <Describe labels, help text, validation, error, disabled, and focus treatment.>
- **Feedback and content states:** <Describe loading, empty, error, and success patterns.>
- **Responsive behavior:** <Describe shared component adaptation across supported viewports.>
- **Accessibility:** <Describe verified keyboard, focus, contrast, motion, labeling, and touch-target rules.>
- **Icons and imagery:** <Describe approved sources, sizing, tone, and alternatives when relevant.>

## Do's and Don'ts

- Do <state a concrete, evidence-based rule>.
- Don't <state a concrete inconsistency or misuse to avoid>.

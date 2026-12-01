---
feature: <feature-name>
stage: figma-prompt-pack
date: YYYY-MM-DD
author: <name>
contributors: []
reviewers: []
related_pr: <url-or-na>
related_issue: <url-or-id>
related_spec: docs/ai-sdlc/01-specs/YYYY-MM-DD-<feature>.md
related_ux_design: <path-or-na>
---

# Figma Prompt Pack: <feature>
<sub>AI Metrics: rev <code>1</code> | artifacts <code>n</code> | clarifications <code>n</code></sub>

<!-- guidance: Keep this compact AI Metrics line updated when the document changes. -->
<!-- guidance: This is an optional starting point for design exploration, not UX approval or implementation readiness. -->

## References

- Spec: `docs/ai-sdlc/01-specs/YYYY-MM-DD-<feature>.md`
- Existing UX Design:
  <!-- guidance: Link `docs/ai-sdlc/02-ux-designs/...` if this prompt pack revises an existing design. -->
- Design System: `DESIGN.md | N/A - not present`
  <!-- guidance: Link workspace-root DESIGN.md when it exists; its tokens and shared visual rules constrain these prompts. -->
- Additional Product / Design Context:
  <!-- guidance: Link other component-library notes, approved guidance, or screenshots when available. -->

## Context Prompt

```text
Create Figma screens for <feature> in <product>. The target user is <user>. The user needs to <job>. The design should support <primary outcome> while avoiding <non-goals>.
```

## Screen Prompts

- Screen:
  ```text
  Design a <screen-name> screen where the user can <main action>. Include <critical content>, <primary action>, and <secondary action>. Use existing product patterns where possible.
  ```

## State and Variant Prompts

- Loading:
- Empty:
- Error:
- Success:
- Disabled / permission:
<!-- guidance: Ask for real UI states that implementation and QA will need later. -->

## Responsive Prompt

```text
Create desktop and mobile variants. Preserve the same user flow, prioritize the primary action, and make long content readable without horizontal scrolling.
```

## Accessibility and Copy Prompt

```text
Review the design for keyboard navigation, focus order, visible labels, contrast, motion sensitivity, and concise user-facing copy.
```

## Design-System Constraint Prompt

```text
Follow workspace-root DESIGN.md when it exists and use the existing design system before introducing new components. If a new shared pattern is needed, name it, explain why existing components are insufficient, and mark it as a proposal requiring design-system approval.
```

## Critique / Refinement Prompt

```text
Evaluate the generated screens for clarity, hierarchy, accessibility, responsive behavior, missing states, and implementation feasibility. List concrete revisions before treating the design as ready for UX review.
```

## Notes for Designer

- 
<!-- guidance: Capture product-specific constraints or designer preferences that should influence the generated result. -->

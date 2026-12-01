# Designer Guidelines for AI SDLC, Figma MCP, and AI-Assisted Handoff

This document explains how designers, product owners, and reviewers should prepare Figma files and design notes so AI coding assistants can create accurate AI SDLC specs, UX handoffs, prompt packs, task plans, implementation plans, tests, reviews, and release notes.

Main rule: AI should not have to guess. If a screen, state, rule, or flow matters, it must be visible, named, linked, and documented.

## Why This Matters

When a Figma file is unclear, an AI coding assistant may treat screens as drafts, miss hidden states, misunderstand flows, or skip required screens because it cannot prove they are required. This usually happens when final screens are mixed with experiments, frames are unnamed or duplicated, mobile/tablet behavior is implied, important states are missing, business rules live only in chat, direct node links are not provided, or designs do not map to the feature spec and acceptance criteria.

The AI SDLC workflow prevents this by turning design intent into durable repo artifacts under `docs/ai-sdlc/`. The designer's job is to make Figma inspectable, traceable, and testable.

## Designer Must Provide

Before asking an AI coding assistant or engineer to use a Figma design, provide:

- Figma file, page, and direct final frame links.
- Design owner and design status.
- Screen inventory with required frames, roles, entry/exit paths, states, and status.
- Must-implement screens and out-of-scope screens.
- Responsive requirements for desktop, tablet, and mobile when relevant.
- Required flow, interaction, modal, drawer, dropdown, tooltip, and toast behavior.
- Production-like copy and realistic sample data.
- Accessibility expectations.
- Design-system references, including project `DESIGN.md` when available.
- Implementation-ready asset notes.
- Known blockers and open questions.

If a critical item is missing, keep the design status as `Draft` or `Blocked`.

## Figma File Structure

In Figma, a **file** contains **pages**, and each page contains **frames**, components, or supporting notes. This structure is a page-naming convention for separating implementation-ready work from flows, reusable components, responsive variants, and archived exploration.

For example, a Figma file for a subscription-management feature could appear in the Figma sidebar like this:

```text
Subscription Management.fig

├── 00 Cover
│   └── Feature summary, owner, status, and important links
│
├── 01 AI Handoff
│   ├── Screen Inventory
│   ├── 01.00 - Plans - Desktop - Default
│   ├── 01.01 - Plans - Desktop - Loading
│   ├── 01.02 - Plans - Desktop - Error
│   ├── 02.00 - Checkout - Desktop - Default
│   ├── 02.01 - Checkout - Desktop - Validation Error
│   └── 03.00 - Payment Success - Desktop - Default
│
├── 02 Flow
│   └── Plans → Checkout → Payment → Success
│
├── 03 Components
│   ├── Plan Card
│   ├── Plan Card / Selected
│   ├── Payment Form
│   └── Payment Form / Error
│
├── 04 Design System
│   ├── Colors
│   ├── Typography
│   ├── Spacing
│   └── Icons
│
├── 05 Responsive
│   ├── Plans / Tablet
│   ├── Plans / Mobile
│   ├── Checkout / Tablet
│   └── Checkout / Mobile
│
└── 99 Archive
    ├── Rejected plan-card concept
    └── Old checkout design
```

Here, `00 Cover` through `99 Archive` are Figma **pages**. Items nested below them are Figma **frames**, components, flows, or notes. The numbered page names keep the pages in a predictable order in Figma's sidebar.

Every Figma file shared with an AI coding assistant through MCP should use the following page structure:

| Page | Purpose |
| --- | --- |
| `00 Cover` | Project name, feature name, owner, design status, last updated date, and important links. |
| `01 AI Handoff` | Final screens only. These are the screens the AI coding assistant should inspect and implementation should follow. |
| `02 Flow` | User journeys, navigation maps, branching paths, and prototype links. |
| `03 Components` | Reusable components and required states. |
| `04 Design System` | Colors, type, spacing, radius, shadows, icons, grid, and token references. |
| `05 Responsive` | Desktop, tablet, and mobile variants with breakpoint behavior. |
| `99 Archive` | Old ideas, rejected designs, experiments, and non-implementation work. |

The most important boundary is `01 AI Handoff`: it contains the final frames engineering should implement. Do not put final implementation screens only in exploration pages, and do not leave rejected frames beside approved frames without labels. Anything in `99 Archive` should be treated as non-implementation material.

MCP inspection is optional and requires an available connection plus user authorization. When MCP is unavailable, provide direct frame links together with screenshots, exports, or written design context. The AI coding assistant must state what it could inspect and must not claim to have verified inaccessible frames.

## Frame Naming

Use this format for final frames:

```text
<flow-number>.<screen-number> - <screen-name> - <viewport> - <state>
```

Examples:

```text
01.00 - Login - Desktop - Default
01.01 - Login - Desktop - Error
02.00 - Dashboard - Desktop - Loaded
02.01 - Dashboard - Desktop - Empty
02.02 - Dashboard - Desktop - Loading
03.00 - Settings - Mobile - Default
```

Rules:

- Every final frame must have a unique ID.
- Related states must share the same base screen number.
- Screen names should be product-readable.
- Viewport must be `Desktop`, `Tablet`, or `Mobile`.
- State should be `Default`, `Loading`, `Empty`, `Error`, `Success`, `Disabled`, `Permission`, or a product-specific state.
- Rejected or reference-only frames must include `Do Not Implement` in the frame name.

## Screen Inventory

Create one frame named `Screen Inventory` in `01 AI Handoff`.

Include this table:

| ID | Figma Frame | User / Role | Purpose | Entry | Exit / Next | Required States | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 01.00 | Login - Desktop - Default | Guest | Authenticate user | App URL | Dashboard | Default, Loading, Error | Approved |
| 02.00 | Dashboard - Desktop - Loaded | Authenticated user | Review workspace summary | Login success | Details, Settings | Loaded, Empty, Error | Approved |

Status values:

- `Draft`: not ready for implementation.
- `Ready for Review`: designer believes the frame is complete but needs review.
- `Approved`: ready for implementation.
- `Blocked`: missing decision or dependency.
- `Superseded`: replaced by another frame.

If a frame is not in the inventory, the AI coding assistant and engineering should treat it as non-required until the designer confirms otherwise.

## Readiness Checklist

A design is ready for AI SDLC review when these areas are covered or explicitly marked `N/A - <reason>`.

| Area | Required Details |
| --- | --- |
| Flow states | Default, loading, empty, error, success, disabled, permission denied, validation error, long content, short content, first-time use, returning user, and offline/unavailable service when relevant. |
| Component states | Default, hover, focus, active/pressed, disabled, selected, error, and loading. |
| Responsive behavior | Desktop, tablet, and mobile frames when behavior matters; breakpoint values; grid; stacking; navigation; table, form, modal/drawer, sticky, scroll, wrapping, truncation, image cropping, min/max width behavior. |
| Flow and interaction | Starting point, user action, system response, success path, error path, recovery path, exit path, permission/role variation, and triggers for modals, drawers, dropdowns, tooltips, and toasts. |
| Copy and content | Headings, labels, helper text, button text, empty states, validation messages, errors, success messages, confirmation text, tooltips, table columns, and realistic sample data. |
| Accessibility | Contrast expectations, keyboard focus states, visible labels, required-field indicators, error placement, reading order, touch target size, icon-only button labels, modal focus behavior, non-color status indicators, and reduced-motion expectations. |
| Dense interfaces | For dashboards, charts, tables, and admin tools, include scanning, filtering, keyboard use, and readable data-density notes. |
| Design system | Link or include project `DESIGN.md` when available; include color tokens, type styles, spacing, radius, elevation, layout grid, icon library, component library, theme modes, variants, and new component proposals. |
| Assets | Icons named and reusable; logos grouped; images marked final or placeholder; export settings defined; decorative/content assets separated; screenshots avoided for editable UI; meaningful image alt-text intent documented. |

Do not expect an AI coding assistant to infer mobile behavior from desktop-only screens. Prototype links are helpful, but they are not enough; add labels or annotations when a transition carries business meaning.

Avoid `Lorem ipsum`, generic labels such as `Title`, `Text`, or `Button`, fake repeated rows with no domain meaning, copy flattened into images, and comments that contradict visible screen text.

Prefer named styles and components. Detached one-off styling should be explained or avoided.

## Primary Design-Facing AI SDLC Skills

Designers do not need to run these skills directly, but their Figma file and notes must support them.

| Skill | When It Is Used | Designer Responsibility |
| --- | --- | --- |
| `ai-sdlc-spec-author` | A feature, redesign, or behavior change needs written scope before design or development. It produces a spec in `docs/ai-sdlc/01-specs/` with Summary and Current Behavior in business terms, Proposed Behavior (workflows, business rules, and examples) and concise Acceptance Criteria, decisions needed, limitations and assumptions, and an `Artifact Plan` using `required`, `inline`, `not-needed`, or `defer`. | Confirm whether UX/Figma work is required, ensure business rules include visible UI behavior, and call out screens or flows that must not be skipped. |
| `ai-sdlc-figma-prompt-author` | The team wants prompt packs for first-pass Figma screens or variants. It produces screen, state, responsive, accessibility, copy, design-system, critique, and refinement prompts. | Treat prompt packs as exploration only. Review generated designs manually, refine weak screens, remove or label rejected variants, and convert selected concepts into implementation-ready frames. |
| `ai-sdlc-ui-design-system-initializer` | The team needs to generate or refresh project-level `DESIGN.md`. It produces product experience principles, visual language, design tokens/rules, layout, copy, accessibility, asset/icon rules, AI/Figma handoff rules, gaps, and follow-up questions. | Validate that `DESIGN.md` reflects the real product style, keep it updated when brand/components/layout/accessibility standards change, and link it from future specs, UX handoffs, prompt packs, task plans, and implementation work when relevant. |
| `ai-sdlc-ux-handoff-author` | Approved designs need to become an implementation-ready UX handoff in `docs/ai-sdlc/02-ux-designs/`. It records design evidence, screen inventory, states, responsive behavior, accessibility, content, open questions, and signoff. | Provide stable final-frame links and inspection access or equivalent evidence, resolve or clearly mark blockers, and confirm which frames are approved for implementation. |

Downstream planning, implementation, testing, and review skills should consume the approved UX handoff instead of independently reinterpreting raw Figma exploration.

## Handoff Template

Use this when sending a Figma link to an AI coding assistant or engineer:

```text
Feature:
Design owner:
Design status: Draft / Ready for Review / Approved / Blocked / Superseded
Figma file:
Figma page:
Final frame links:
Must-implement screens:
Out-of-scope screens:
Target platforms/viewports:
Responsive requirements:
Required states:
Design-system references:
Accessibility notes:
Known blockers:
Open questions:
```

## Final Principle

For AI-assisted delivery, a beautiful design is not enough. The design must also be inspectable, traceable, and testable. If the AI coding assistant can identify the frame, understand the state, trace the flow, and connect it to acceptance criteria, the screen is much less likely to be missed or removed.

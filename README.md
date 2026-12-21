# IgniteForge

<img src="docs/assets/igniteforge-logo.png" alt="IgniteForge by Ignite Solutions" width="600">

[![Python CI](https://github.com/ignitesol/igniteforge/actions/workflows/python-ci.yml/badge.svg)](https://github.com/ignitesol/igniteforge/actions/workflows/python-ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

**An AI-augmented software development lifecycle for new projects and existing repositories.**

[Why IgniteForge](#why-igniteforge) · [Quick start](#quick-start) ·
[How it works](#how-it-works) · [Available skills](#available-skills) ·
[CLI reference](docs/cli-reference.md) · [Contributing](CONTRIBUTING.md)

## Why IgniteForge

**AI makes code cheap. Building the right thing, and building it to last, is
still the hard part.**

IgniteForge brings AI into every stage of software delivery, from the first
requirement to the release plan.

**For the business**, that means agreeing on what to build before committing
engineering time, seeing why decisions were made, and releasing with a plan for
when things go wrong. The project's knowledge stays with the project as people
change.

**For engineering**, it means assistants work from written rules and agreed
specs. Tests check what was asked for, and another engineer or assistant can
pick up the work mid-task.

Each stage leaves a written record that the next stage builds on and is checked
against.

- **Agree on success before writing code.** Define scope, exclusions, and
  acceptance criteria so every later step can be measured against them.
- **Write project rules once.** Give every stage the same architecture,
  data-handling, and security constraints.
- **Record decisions and keep them current.** Capture the options considered and
  why the team chose its approach. Update the linked documents when it changes.
- **Plan tests first and build in small, logged steps.** Use acceptance criteria
  to plan tests, then keep a task ledger that people can review and resume.
- **Review against the agreement.** Check the implementation against the spec,
  design, and test plan. Add a security audit for higher-risk changes.
- **Plan how to recover.** Write down how to roll out the change, what to
  monitor, and how to roll back if needed.
- **Match the process to the risk.** A typo may need no documents. A payment
  integration can need the full workflow.
- **Keep people accountable for decisions.** Assistants draft specs, designs,
  code, tests, and release plans for people to review and approve.

IgniteForge works with GitHub Copilot, Codex, and Claude, including on products
that span multiple repositories. Keep the Markdown project guidance and
delivery records in the repository or in a separate workspace.

## Quick Start

You need Git, Bash, and Python 3.11 or newer with `venv` support.

### 1. Install IgniteForge

```bash
# Clone IgniteForge and install its local environment and CLI launcher.
git clone https://github.com/ignitesol/igniteforge.git
cd igniteforge
./setup.sh
```

Setup creates or updates `.venv/` and installs the `igniteforge` launcher in
`~/.local/bin`. Follow the printed instructions if you need to add that directory
to your `PATH`. Rerun setup after pulling IgniteForge updates. Existing scripts
can still use the `ignite-dev-kit` alias.

### 2. Prepare and check your project

> [!IMPORTANT]
> `init` creates missing files and replaces changed template-managed skills,
> assistant configuration, and workflow guides. It preserves existing
> `.ai-dev/` files. Use `--missing-only` to keep existing template content.
> Each sync updates `.ai-tooling.json` and adds missing `.gitignore` rules for
> installed skill directories and machine-local context. See
> [Safe to rerun](#safe-to-rerun).

If you're starting a new project, create its directory before running `init`.

```bash
# Replace this path with your project directory.
igniteforge init --target /path/to/my-project
# After sync completes, check managed files and the saved skill selection.
igniteforge status --target /path/to/my-project
```

In the interactive init menu, choose **Sync everything**, then **Exit tool**.
New projects start with all skills selected. Later runs reuse saved selections.
If you [install a subset of skills](docs/cli-reference.md#selective-skill-install),
include `ai-sdlc-system-files-initializer` and `ai-sdlc-spec-author` for step 3.

### 3. Write the project rules and start your first feature

Open your target project in your AI assistant and ask it to fill in the
starter guidance:

```text
Use the ai-sdlc-system-files-initializer skill to initialize this project's
.ai-dev/ARCHITECTURE.md, .ai-dev/LEGAL.md, and .ai-dev/SECURITY.md. Inspect the
repository, ask me about missing policy requirements, and help me review the
results.
```

Review and commit the guidance. To check required sections and remaining TODOs,
run this from the **IgniteForge checkout**:

```bash
.venv/bin/python tools/validate_system_files.py --root /path/to/my-project
```

Then ask your assistant to draft a spec:

```text
Use the ai-sdlc-spec-author skill to draft a spec for <your feature>. Include an
artifact plan for the later stages based on the change's risk.
```

The artifact plan tells you which skills to use next. See
`docs/ai-sdlc/README.md` in the target project for the full workflow.

## What You Get

- Shared skills and assistant configuration for GitHub Copilot, Codex, and Claude.
- Project guidance for architecture, data handling, and security under `.ai-dev/`.
- An AI SDLC workspace for specs, UX handoffs, technical designs, tasks, tests,
  reviews, and releases.
- A terminal dashboard for inspecting and updating multiple local projects.

A scaffolded project includes:

```text
my-project/
├── .github/skills/
├── .codex/skills/
├── .claude/skills/
├── .ai-dev/
│   ├── ARCHITECTURE.md
│   ├── LEGAL.md
│   ├── SECURITY.md
│   └── README.md
├── .ai-tooling.json
├── docs/ai-sdlc/
└── tools/validate_ai_sdlc_artifacts.py
```

Teams that prefer to keep these files out of the repository can install skills
globally (`--skills-location global`) and move `.ai-dev/`, `docs/ai-sdlc/`, and
`tools/` to a separate folder (`--workspace DIR`). See
[Keeping AI files out of the repository](docs/cli-reference.md#keeping-ai-files-out-of-the-repository).

The assistant folders also receive tool-specific configuration. Optional system
participant files are created separately through
[AI SDLC context setup](docs/cli-reference.md#ai-sdlc-context).

## How It Works

### Project constraints

The `.ai-dev/` files describe how your team builds software, handles data, and
protects systems. They are constraints, not background reading: every AI SDLC
skill reads them before planning, implementing, or reviewing a change, and
Claude's `CLAUDE.md` and Copilot's agent configuration load them as project
context. Claude is also instructed to flag violations with file citations.

Setup creates these files with headings and TODO guidance. The
`ai-sdlc-system-files-initializer` skill fills them in from your repository and
your team's policy answers.

### The feature workflow

For larger changes, each stage has a skill and a folder under `docs/ai-sdlc/`:

| Step | Stage | Skill | Output |
| --- | --- | --- | --- |
| 1 | Feature spec | `ai-sdlc-spec-author` | `01-specs/` |
| 2 | UX handoff (UI work) | `ai-sdlc-ux-handoff-author` | `02-ux-designs/` |
| 3 | Technical design | `ai-sdlc-design-author` | `02-designs/` |
| 4 | Task plan | `ai-sdlc-implementation-planner` | `03-tasks/` |
| 5 | Test plan | `ai-sdlc-test-strategy` | `04-test-plans/` |
| 6 | Implementation | `ai-sdlc-implementer` | Code, tests, and the updated task ledger |
| 7 | Review | `ai-sdlc-pr-review` | `05-reviews/` |
| 8 | Release readiness | `ai-sdlc-release-readiness` | `06-releases/` |

Three rules keep the workflow useful without turning it into ceremony:

- **Each spec has an artifact plan.** The spec marks every later stage as
  `required`, `inline`, `not-needed`, or `defer`, so the team agrees up front
  which documents the feature needs.
- **One slug links the documents.** Files share a `YYYY-MM-DD-<feature-slug>.md`
  name across stage folders. When a later stage changes the approach, the
  linked documents are reconciled instead of drifting apart.
- **Process scales with risk.** Skip stages that do not add value and note why.

| Change type | Typical documents |
| --- | --- |
| Typo, docs, or comment | None |
| Small bug fix | Brief spec and test plan |
| Refactor | Test plan and review; spec, design, and tasks when complex |
| New feature | Spec and test plan; UX handoff when UI-facing, design when ambiguous |
| Large or high-risk feature | Every stage; UX handoff when UI-facing |

Production-impacting changes also get release readiness notes. Before
implementation starts, `tools/validate_ai_sdlc_artifacts.py` checks that any UX
handoff, technical design, or test plan the artifact plan marks as `required`
exists. The workspace provides guidance and validation tools; it is not
enforced by CI in the current version.

For example, a large payment gateway integration produces:

```text
docs/ai-sdlc/
├── 01-specs/2026-02-24-payment-gateway.md          # requirements and acceptance criteria
├── 02-designs/2026-02-24-payment-gateway.md        # API choices, security model, errors
├── 03-tasks/2026-02-24-payment-gateway.md          # ordered steps and live ledger
├── 04-test-plans/2026-02-24-payment-gateway.md     # unit, integration, and rollback tests
├── 05-reviews/2026-02-24-payment-gateway-security.md
└── 06-releases/2026-02-24-payment-gateway.md       # rollout, monitoring, and rollback
```

### Multi-repository systems

When a product spans several repositories, `.ai-dev/ai-sdlc.json` records the
participating repositories and their roles. It is checked in and can be shared
across those repositories. Each developer maps the participants to local
checkouts in `.ai-dev/ai-sdlc.local.json`, which Git ignores, so assistants can
inspect sibling repositories and run cross-repository security audits. See
[AI SDLC context](docs/cli-reference.md#ai-sdlc-context) for setup.

## Available Skills

| Name | Description |
| --- | --- |
| `ai-sdlc-system-files-initializer` | Populate `.ai-dev/ARCHITECTURE.md`, `.ai-dev/LEGAL.md`, and `.ai-dev/SECURITY.md` from real codebase patterns and team policy inputs. |
| `ai-sdlc-ui-design-system-initializer` | Build repository-specific UI design-system guidance from existing product patterns and approved references. |
| `ai-sdlc-spec-author` | Draft/refine feature specifications with scope, assumptions, and acceptance criteria in `docs/ai-sdlc/01-specs/`. |
| `ai-sdlc-figma-prompt-author` | Draft optional prompt packs from specs for creating first-pass Figma screens in `docs/ai-sdlc/02-ux-designs/`. |
| `ai-sdlc-ux-handoff-author` | Author UX and Figma handoff notes for major UI-facing work in `docs/ai-sdlc/02-ux-designs/`. |
| `ai-sdlc-design-author` | Author technical design notes with tradeoffs, risks, and alternatives in `docs/ai-sdlc/02-designs/`. |
| `ai-sdlc-implementation-planner` | Break approved specs/designs into executable task plans in `docs/ai-sdlc/03-tasks/`. |
| `ai-sdlc-test-strategy` | Create risk-based test plans in `docs/ai-sdlc/04-test-plans/`. |
| `ai-sdlc-implementer` | Implement approved task plans while keeping changes scoped, tested, and traceable to the source documents. |
| `ai-sdlc-pr-review` | Perform structured implementation reviews and capture findings in `docs/ai-sdlc/05-reviews/`. |
| `ai-sdlc-release-readiness` | Prepare rollout/monitoring/rollback notes in `docs/ai-sdlc/06-releases/`. |
| `ai-sdlc-system-security-audit` | Orchestrate repo, participant, or system-level security audits by applying security best-practice checks to selected repos and consolidating one report. |
| `security-best-practices` | Language/framework security best-practice reviews and secure-by-default guidance for Python, JavaScript/TypeScript, and Go. Adapted from [OpenAI skills](https://github.com/openai/skills/tree/main/skills/.curated). |
| `devops-docker-containerization` | Portable, production-ready Dockerfile templates with multi-stage builds, security hardening, and layer caching. |

To contribute a new skill, see [Adding Skills](docs/adding-skills.md).

## Working With IgniteForge

Run `igniteforge` to open the terminal dashboard. It lets you register
projects, inspect their health, preview and apply updates, and remove entries
for paths that no longer exist.

For direct operations:

| Command | Purpose |
| --- | --- |
| `igniteforge init --target DIR` | Open init tools in an interactive terminal, or sync directly when running without a terminal. |
| `igniteforge init --target DIR --missing-only` | Create missing template files and preserve existing template content; the manifest and ignore rules still update. |
| `igniteforge status --target DIR` | Inspect managed files and show the next action. |

See the [CLI reference](docs/cli-reference.md) for skill selection, project
registry commands, JSON output, update behavior, and optional system context.

### Safe to Rerun

IgniteForge is designed to be run repeatedly against the same project:

- Sync never overwrites existing `.ai-dev/` files, so your completed project
  constraints are kept.
- Other template-managed files, such as installed skills, assistant
  configuration, and workflow guides, are replaced with the current templates.
  Keep project-specific changes in `.ai-dev/` or in your own skills, or use
  `--missing-only` to keep existing template content.
- Removing a skill from the selection stops managing it but does not delete its
  files.
- `.gitignore` receives only the exact skill directories IgniteForge installs;
  the Git index is never changed, and project-owned skills stay under your
  control.
- Renamed skill folders are removed only when they match the shipped files and
  are not tracked by Git. Edited or tracked folders are reported and kept.
- Project updates from the dashboard are previewed and confirmed before they
  are applied.

## VS Code Extension

The companion extension source includes guided setup, a project dashboard,
workspace status, and navigation through AI SDLC documents. Project operations
delegate to the Python CLI.

A supported public VSIX download and Marketplace release are not currently
available. Use the CLI above to get started. Building the extension from source
requires Node.js 22 or newer and npm.

- [Extension development and features](vscode-extension/README.md)
- [Packaging and distribution](docs/vscode-extension-distribution.md)
- [Maintainer onboarding test guide](docs/vscode-onboarding-e2e-test.md)

## Documentation

**Developers and AI agents**

- [AI SDLC workflow](templates/root/docs/ai-sdlc/README.md): stages, artifact
  plans, naming, and skip rules.
- [Developer and AI agent skill guide](templates/root/docs/ai-sdlc/guides/developer-skill-guide.md):
  which skills to use for each kind of change.
- [Project constraint guide](templates/root/.ai-dev/README.md): what belongs in
  `.ai-dev/` and how assistants use it.
- [CLI reference](docs/cli-reference.md) and
  [validation commands](docs/cli-reference.md#validation).

**Designers**

- [Designer handoff guide](templates/root/docs/ai-sdlc/guides/designer-guide.md):
  prepare Figma files and design evidence that assistants can implement from.

**Maintainers**

- [Adding skills](docs/adding-skills.md)
- [Releasing IgniteForge](docs/releasing.md)
- [VS Code extension distribution](docs/vscode-extension-distribution.md)

## Community and Support

IgniteForge is maintained by Ignite Solutions India Pvt. Ltd.

- Read [CONTRIBUTING.md](CONTRIBUTING.md) before proposing a change.
- Use the [issue chooser](https://github.com/ignitesol/igniteforge/issues/new/choose)
  for bugs, feature requests, and support questions.
- Review [SUPPORT.md](SUPPORT.md) for support scope and expectations.
- Report suspected vulnerabilities privately by following
  [SECURITY.md](SECURITY.md).
- Participation is governed by the
  [Code of Conduct](CODE_OF_CONDUCT.md).

## License

IgniteForge is licensed under the [Apache License 2.0](LICENSE), copyright 2026
Ignite Solutions India Pvt. Ltd.

Bundled and adapted third-party material remains under its original license. See
[Third-Party Notices](THIRD_PARTY_NOTICES.md) for sources, licenses, and local
modifications. The Apache License 2.0 grants only the limited trademark
permissions described in Section 6. See [Trademarks](TRADEMARKS.md) for use of
the IgniteForge, IgniteSol, Ignite Solutions, and Ignite Solutions India Pvt. Ltd.
names and logos.

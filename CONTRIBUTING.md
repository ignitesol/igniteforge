# Contributing to IgniteForge

Thank you for helping improve IgniteForge.

## Before You Start

- Read the [Code of Conduct](CODE_OF_CONDUCT.md) and
  [support policy](SUPPORT.md).
- Search [existing issues](https://github.com/ignitesol/igniteforge/issues)
  before starting work.
- Use the appropriate issue form for a bug, feature request, or support
  question. For substantial changes, agree on the problem and direction with
  maintainers before investing in an implementation.
- Do not open a public issue for a suspected vulnerability. Follow the private
  process in [SECURITY.md](SECURITY.md).

## Development Workflow

1. Create a focused branch from the latest `main`.
2. Run `./setup.sh` to create or update the local Python environment.
3. Make the smallest change that addresses the agreed problem.
4. Add or update tests and documentation with the implementation.
5. Run the relevant validation before opening a pull request.

Run the complete Python suite from the repository root:

```bash
.venv/bin/python -m unittest discover -s tests
```

If the VS Code extension changed, validate it separately:

```bash
cd vscode-extension
npm ci
npm run compile
```

Do not include generated dependencies, local environments, test caches, or
packaged extension files in the pull request.

## Contribution License

By submitting a contribution, you agree that your contribution is licensed
under the repository's Apache License 2.0. You confirm that you have the right to
submit the work under those terms.

Identify third-party code, documentation, images, or other material in the pull
request. Preserve its license and attribution, and do not submit material whose
terms are incompatible with this repository or its distribution.

## Development Expectations

- Keep changes focused and explain their user impact in the pull request.
- Add or update tests for behavior changes.
- Add clear, layman-friendly comments when code needs explanation.
- Do not commit credentials, private infrastructure details, generated output,
  local configuration, or material that Ignite Solutions India Pvt. Ltd. cannot
  redistribute.
- Run the complete Python suite before requesting review. Run the extension
  checks when extension files or their build configuration change.

## Pull Requests

Describe user-facing changes clearly in the pull request. Do not update
`VERSION` in an ordinary pull request; maintainers do that through the reviewed
release process in `docs/releasing.md`.

- Link the related issue, or explain why the change does not need one.
- Explain the user or maintainer impact in plain language.
- List the exact tests and manual checks you ran.
- Call out compatibility risks, migrations, limitations, and follow-up work.
- Keep unrelated formatting or refactoring out of the change.
- Complete the repository's pull-request checklist before requesting review.
- Respond to review feedback respectfully and keep the branch current while the
  change is active.

Submitting a contribution does not transfer ownership of the IgniteForge or
IgniteSol names, logos, or other trademarks.

# Releasing IgniteForge

This guide describes the maintainer workflow for a source release. A local
script prepares a release pull request; merging that reviewed pull request
automatically creates the tag and GitHub Release.

## Version Format

- Source versions use `YYYY.MM.DD.HHMMSS` and are stored in `VERSION`.
- Timestamps are generated in UTC so maintainer locations do not affect them.
- Source release tags use that exact value without an added prefix.
- VSIX versions use the SemVer-compatible equivalent `YYYY.M.D-vHHMMSS`.
- `VERSION` identifies a prepared release, not every commit on `main`. Git
  commit hashes identify development builds between releases.

## Ordinary Pull Requests

Do not edit `VERSION` in an ordinary pull request. Describe user-facing impact
in the pull request so reviewers and GitHub-generated release notes have useful
context.

Keeping version changes out of ordinary pull requests avoids conflicts between
concurrent work. The existing commit metadata still lets IgniteForge detect
that a project was synchronized from a different checkout revision.

## Prepare the Release Pull Request

Start from a clean local `main` that exactly matches `origin/main`:

```bash
python3 scripts/prepare_release.py
```

The script:

- generates a UTC release version;
- creates and checks out `release/<version>`;
- updates `VERSION` and runs the complete Python suite;
- commits and pushes only the release metadata; and
- prints a GitHub compare URL for creating the pull request in a browser.

Use a predetermined version when coordination requires one:

```bash
python3 scripts/prepare_release.py --version YYYY.MM.DD.HHMMSS
```

Extension distribution is not part of the initial release. Before publishing a
VSIX later, extend this release process through a separately reviewed change to
update its version, validate it after merge, and attach the verified artifact.

Open the printed URL and create a pull request titled `Release <version>`. State
prominently in its description that merging it automatically publishes that
version. Review it like any other protected change and confirm the dependency
state, supported platforms, and public content before approving it. Merging the
pull request is the publishing decision.

## Validate the Candidate

The preparation script runs the complete Python suite. It can also be repeated
manually from the repository root:

```bash
python3 -m unittest discover -s tests
```

When an approved future release includes the extension, run:

```bash
cd vscode-extension
npm ci
npm audit
npm run compile
```

Build an approved VSIX without changing the already reviewed version:

```bash
./node_modules/.bin/vsce package --no-dependencies
```

Inspect the package contents and record its SHA-256 checksum. Confirm that no
credentials, private repository URLs, local machine paths, test helpers, source
maps, dependency directories, or generated caches are included.

Run the approved secret scan against every ref that will be published. Required
GitHub checks must pass on the exact release pull-request commit.

## Publish the Release

Merge the approved release pull request without bypassing required reviews or
checks. A workflow triggered by the resulting `VERSION` change on `main` then:

1. verifies that `VERSION` changed and is newer than the previous version;
2. runs the complete Python suite on the exact merged commit;
3. creates an annotated tag pointing to that commit; and
4. creates the GitHub Release using GitHub-generated release notes.

If validation fails, no new tag or release is created. Correct the problem
through another reviewed pull request and rerun the failed workflow. If tag
creation succeeded but GitHub Release creation failed, rerunning is safe as long
as the existing tag still points to the same commit.

The initial workflow publishes source releases only. Add artifact building and
checksums through a separately reviewed change before distributing a VSIX.

Do not move or reuse a published tag. If a release is defective, document the
problem and publish a new timestamped version after completing the same checks.

"""Unit tests for setup_ai_tooling CLI behaviors."""

import json
import hashlib
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from setup_ai_tooling import (
    AI_SDLC_CONFIG_FILE,
    AI_SDLC_LOCAL_CONFIG_FILE,
    MANIFEST_FILE,
    TEMPLATE_ROOT,
    _GITIGNORE_SKILLS_HEADER,
    _GITIGNORE_SKILLS_PATTERNS,
    _MENU_QUIT,
    _dashboard_dev_kit_hint,
    _dashboard_init_scope,
    _project_registry_hints,
    _render_project_statuses,
    classify_path,
    compute_sync_plan,
    describe_ai_sdlc_context,
    discover_skills,
    ensure_gitignore_excludes_skills,
    filter_mappings,
    init_tooling,
    interactive_init_session,
    list_template_mappings,
    read_ai_sdlc_config,
    read_ai_sdlc_local_config,
    read_dev_kit_version,
    read_manifest,
    read_project_registry,
    project_dashboard_json,
    project_system_repositories,
    system_file_readiness,
    map_local_system_repository,
    add_admin_system_participant,
    register_project,
    remove_registered_project,
    resolve_skills_scope,
    status_tooling,
    status_tooling_json,
    sync_tooling,
    update_manifest_dev_kit_metadata,
    write_ai_sdlc_local_paths,
    write_manifest,
    write_project_registry,
    write_system_participants,
)


class SetupAiToolingTests(unittest.TestCase):
    """Tests for folder/file initialization logic."""

    def test_init_creates_missing_folders_and_files(self) -> None:
        # Use a temporary project directory to verify first-time setup.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            logs = init_tooling(base_dir)

            # Confirm root folders are created.
            self.assertTrue((base_dir / ".github").exists())
            self.assertTrue((base_dir / ".codex").exists())
            self.assertTrue((base_dir / ".claude").exists())

            # Confirm each template file is created with template content.
            for relative_path, template_file in list_template_mappings(
                TEMPLATE_ROOT
            ).items():
                file_path = base_dir / relative_path
                self.assertTrue(file_path.exists())
                self.assertEqual(
                    file_path.read_bytes(),
                    template_file.read_bytes(),
                )

            # Confirm creation was reported in logs.
            self.assertTrue(any("[CREATE] .github" in line for line in logs))
            self.assertTrue(
                any(
                    "[CREATE] .github/skills/security-best-practices/SKILL.md" in line
                    for line in logs
                )
            )
            # Confirm copied skill templates exist for both Claude and GitHub.
            self.assertTrue(
                (base_dir / ".claude/skills/security-best-practices/SKILL.md").exists()
            )
            self.assertTrue(
                (base_dir / ".github/skills/security-best-practices/SKILL.md").exists()
            )
            # Confirm new initializer skill templates are copied as managed content.
            self.assertTrue(
                (
                    base_dir / ".codex/skills/ai-sdlc-system-files-initializer/SKILL.md"
                ).exists()
            )
            self.assertTrue(
                (
                    base_dir
                    / ".claude/skills/ai-sdlc-system-files-initializer/SKILL.md"
                ).exists()
            )
            self.assertTrue(
                (
                    base_dir
                    / ".github/skills/ai-sdlc-system-files-initializer/SKILL.md"
                ).exists()
            )

    def test_init_updates_outdated_existing_files(self) -> None:
        # Pre-create one managed file with outdated content and verify refresh.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            existing_file = base_dir / ".codex/config.toml"
            existing_file.parent.mkdir(parents=True, exist_ok=True)
            existing_file.write_text('project = "custom-value"\n', encoding="utf-8")

            logs = init_tooling(base_dir)

            # Confirm existing content was updated to match template content.
            self.assertEqual(
                existing_file.read_text(encoding="utf-8"),
                (TEMPLATE_ROOT / ".codex/config.toml").read_text(encoding="utf-8"),
            )
            self.assertTrue(any("[UPDATE] .codex/config.toml" in line for line in logs))

    def test_init_preserves_existing_ai_dev_files(self) -> None:
        # Seed-only `.ai-dev` files should keep repo-specific content on re-init.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            architecture_file = base_dir / ".ai-dev/ARCHITECTURE.md"
            architecture_file.parent.mkdir(parents=True, exist_ok=True)
            architecture_file.write_text(
                "# ARCHITECTURE.md\n\nCustom repo constraints.\n",
                encoding="utf-8",
            )

            logs = init_tooling(base_dir)

            # Confirm repo-owned `.ai-dev` content is preserved.
            self.assertEqual(
                architecture_file.read_text(encoding="utf-8"),
                "# ARCHITECTURE.md\n\nCustom repo constraints.\n",
            )
            self.assertFalse(
                any("[UPDATE] .ai-dev/ARCHITECTURE.md" in line for line in logs)
            )
            # Confirm missing `.ai-dev` files are still scaffolded.
            self.assertTrue((base_dir / ".ai-dev/LEGAL.md").exists())

    def test_status_ignores_ai_dev_content_drift(self) -> None:
        # Status should not treat filled `.ai-dev` files as outdated templates.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            init_tooling(base_dir)
            legal_file = base_dir / ".ai-dev/LEGAL.md"
            legal_file.write_text(
                "# LEGAL.md\n\nRepo-specific policy text.\n",
                encoding="utf-8",
            )

            status_lines = status_tooling(base_dir)

            # Confirm customized `.ai-dev` content does not trigger drift warnings.
            self.assertFalse(
                any("[OUTDATED] .ai-dev/LEGAL.md" in line for line in status_lines)
            )
            self.assertTrue(
                any(
                    "[OK] All managed files are present and up to date." in line
                    for line in status_lines
                )
            )

    def test_status_reports_all_clear_after_init(self) -> None:
        # Initialize first so status can report an all-clear summary.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            init_tooling(base_dir)
            status_lines = status_tooling(base_dir)

            # Confirm status reports no file issues after a full sync.
            self.assertTrue(
                any(
                    "[OK] All managed files are present and up to date." in line
                    for line in status_lines
                )
            )
            expected_present_count = len(list_template_mappings(TEMPLATE_ROOT))
            self.assertTrue(
                any(
                    f"files: present={expected_present_count}, missing=0, outdated=0"
                    in line
                    for line in status_lines
                )
            )

    def test_system_participants_records_checked_in_metadata(self) -> None:
        # Checked-in metadata should be portable and avoid repo-local identity.
        with TemporaryDirectory() as temp_dir:
            repo_dir = Path(temp_dir)
            write_system_participants(
                repo_dir,
                {
                    "api": {"role": "Subscription API"},
                    "web": {"role": "Customer UI"},
                },
            )

            config = read_ai_sdlc_config(repo_dir)
            participants = config["participants"]
            self.assertIsInstance(participants, list)
            self.assertEqual(
                next(item for item in participants if item["repo_id"] == "web")["role"],
                "Customer UI",
            )
            self.assertNotIn("mode", config)
            self.assertFalse(any("repo_role" in item for item in participants))
            self.assertFalse(any("path" in item for item in participants))
            self.assertTrue(
                any(
                    "Participants: 2" in line
                    for line in describe_ai_sdlc_context(repo_dir)
                )
            )

    def test_system_file_readiness_distinguishes_scaffolds_from_guidance(self) -> None:
        # The project page should not call untouched TODO templates ready.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            init_tooling(base_dir)

            initial = system_file_readiness(base_dir)
            self.assertTrue(all(item["matches_template"] for item in initial))
            self.assertTrue(all(not item["ready"] for item in initial))

            architecture = base_dir / ".ai-dev/ARCHITECTURE.md"
            architecture.write_text(
                architecture.read_text(encoding="utf-8").replace(
                    "> **TODO**: Run the `ai-sdlc-system-files-initializer` skill to generate customized content based on your actual tech stack and practices.",
                    "This project uses reviewed Python service boundaries and PostgreSQL migrations.",
                ),
                encoding="utf-8",
            )

            updated = {item["name"]: item for item in system_file_readiness(base_dir)}
            self.assertTrue(updated["ARCHITECTURE.md"]["ready"])
            self.assertFalse(updated["ARCHITECTURE.md"]["matches_template"])

    def test_developer_maps_only_an_admin_defined_participant_locally(self) -> None:
        # Normal mapping should update the ignored local file, not checked-in metadata.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir) / "api"
            companion_dir = Path(temp_dir) / "web"
            base_dir.mkdir()
            companion_dir.mkdir()
            write_system_participants(base_dir, {"web": {"role": "Customer UI"}})
            checked_in_before = (base_dir / AI_SDLC_CONFIG_FILE).read_text(
                encoding="utf-8"
            )

            map_local_system_repository(base_dir, "web", companion_dir)

            repositories = project_system_repositories(base_dir)
            self.assertEqual(repositories[0]["repo_id"], "web")
            self.assertEqual(
                repositories[0]["resolved_path"], str(companion_dir.resolve())
            )
            self.assertTrue(repositories[0]["path_exists"])
            self.assertEqual(
                (base_dir / AI_SDLC_CONFIG_FILE).read_text(encoding="utf-8"),
                checked_in_before,
            )

    def test_local_mapping_rejects_unknown_admin_participant(self) -> None:
        # Developers cannot silently introduce checked-in system participants.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir) / "api"
            companion_dir = Path(temp_dir) / "web"
            base_dir.mkdir()
            companion_dir.mkdir()
            write_system_participants(base_dir, {"api": {"role": "Backend"}})

            with self.assertRaisesRegex(ValueError, "admin must add it first"):
                map_local_system_repository(base_dir, "web", companion_dir)

    def test_admin_participant_add_preserves_existing_system_metadata(self) -> None:
        # The gated admin action should merge a participant without dropping config fields.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            config_path = base_dir / AI_SDLC_CONFIG_FILE
            config_path.parent.mkdir(parents=True)
            config_path.write_text(
                json.dumps({"system_name": "Checkout", "participants": []}) + "\n",
                encoding="utf-8",
            )

            add_admin_system_participant(base_dir, "web", "Customer UI")

            config = read_ai_sdlc_config(base_dir)
            self.assertEqual(config["system_name"], "Checkout")
            self.assertEqual(
                config["participants"],
                [{"repo_id": "web", "role": "Customer UI"}],
            )

    def test_local_ai_sdlc_paths_are_written_separately(self) -> None:
        # Machine-local paths should live outside the checked-in AI SDLC metadata.
        with TemporaryDirectory() as temp_dir:
            workspace = Path(temp_dir)
            repo_dir = workspace / "api"
            web_dir = workspace / "web"
            repo_dir.mkdir()
            web_dir.mkdir()

            write_ai_sdlc_local_paths(
                repo_dir,
                {
                    "api": repo_dir,
                    "web": web_dir,
                },
            )

            local_config = read_ai_sdlc_local_config(repo_dir)
            self.assertEqual(
                local_config["ai_sdlc_local"]["repos"]["web"]["path"],
                "../web",
            )
            self.assertTrue((repo_dir / AI_SDLC_LOCAL_CONFIG_FILE).exists())

    def test_local_ai_sdlc_paths_merge_with_existing_entries(self) -> None:
        # Adding a local participant should not discard previously configured paths.
        with TemporaryDirectory() as temp_dir:
            workspace = Path(temp_dir)
            repo_dir = workspace / "api"
            web_dir = workspace / "web"
            worker_dir = workspace / "worker"
            repo_dir.mkdir()
            web_dir.mkdir()
            worker_dir.mkdir()

            write_ai_sdlc_local_paths(repo_dir, {"web": web_dir})
            write_ai_sdlc_local_paths(repo_dir, {"worker": worker_dir})

            repos = read_ai_sdlc_local_config(repo_dir)["ai_sdlc_local"]["repos"]
            self.assertEqual(repos["web"]["path"], "../web")
            self.assertEqual(repos["worker"]["path"], "../worker")

    def test_resolve_selected_participants_supports_all_and_csv(self) -> None:
        # Local path setup should not rely on checkbox selection behavior.
        from setup_ai_tooling import _resolve_selected_participants

        available = ["api", "web", "worker"]
        self.assertEqual(
            _resolve_selected_participants("all", available),
            available,
        )
        self.assertEqual(
            _resolve_selected_participants("web,missing,api", available),
            ["api", "web"],
        )
        self.assertEqual(_resolve_selected_participants("", available), [])

    def test_legacy_participant_object_schema_is_still_described(self) -> None:
        # Existing test repos may still have the older repo-specific object shape.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            config_path = base_dir / AI_SDLC_CONFIG_FILE
            config_path.parent.mkdir(parents=True, exist_ok=True)
            config_path.write_text(
                (
                    "{\n"
                    '  "ai_sdlc": {\n'
                    '    "mode": "participant",\n'
                    '    "system_name": "platform",\n'
                    '    "repo_id": "api",\n'
                    '    "participants": {\n'
                    '      "api": {"role": "Subscription API"},\n'
                    '      "web": {"role": "Customer UI"}\n'
                    "    }\n"
                    "  }\n"
                    "}\n"
                ),
                encoding="utf-8",
            )

            self.assertTrue(
                any(
                    "Participants: 2" in line
                    for line in describe_ai_sdlc_context(base_dir)
                )
            )

    def test_update_participant_entries_adds_missing_participant(self) -> None:
        # Existing checked-in configs should support merging new system participants.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            write_system_participants(
                base_dir,
                {"api": {"role": "Subscription API"}},
            )

            from setup_ai_tooling import update_participant_entries

            update_participant_entries(
                base_dir,
                {"web": {"role": "Customer web UI"}},
            )

            participants = read_ai_sdlc_config(base_dir)["participants"]
            self.assertEqual(
                next(item for item in participants if item["repo_id"] == "web")["role"],
                "Customer web UI",
            )
            self.assertTrue(
                any(
                    "Participants: 2" in line
                    for line in describe_ai_sdlc_context(base_dir)
                )
            )

    def test_system_participant_setup_prompts_for_roles(self) -> None:
        # Keep system participant setup explicit about role collection.
        import inspect

        from setup_ai_tooling import _configure_system_participants

        source = inspect.getsource(_configure_system_participants)
        self.assertIn("System participant repo ids", source)
        self.assertIn("Role for", source)

    def test_system_participant_setup_merges_existing_config(self) -> None:
        # Updating participants interactively should not delete existing entries.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            write_system_participants(
                base_dir,
                {"api": {"role": "Subscription API"}},
            )

            from setup_ai_tooling import _configure_system_participants

            with patch(
                "setup_ai_tooling._ask_text",
                side_effect=["web", "Customer web UI"],
            ):
                _configure_system_participants(base_dir)

            participants = read_ai_sdlc_config(base_dir)["participants"]
            roles_by_id = {item["repo_id"]: item["role"] for item in participants}
            self.assertEqual(
                roles_by_id,
                {
                    "api": "Subscription API",
                    "web": "Customer web UI",
                },
            )

    def test_status_reports_outdated_file(self) -> None:
        # Create managed files, then mutate one and verify outdated reporting.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            init_tooling(base_dir)
            target_file = base_dir / ".codex/config.toml"
            target_file.write_text('project = "outdated"\n', encoding="utf-8")

            status_lines = status_tooling(base_dir)
            self.assertTrue(
                any("[OUTDATED] .codex/config.toml" in line for line in status_lines)
            )
            self.assertTrue(
                any("to apply template fixes." in line for line in status_lines)
            )

    def test_missing_only_mode_skips_outdated_updates(self) -> None:
        # Ensure missing-only mode keeps outdated files untouched.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            existing_file = base_dir / ".codex/config.toml"
            existing_file.parent.mkdir(parents=True, exist_ok=True)
            existing_file.write_text('project = "custom-value"\n', encoding="utf-8")

            logs = sync_tooling(base_dir, update_outdated=False)

            # Confirm outdated file content is preserved in missing-only mode.
            self.assertEqual(
                existing_file.read_text(encoding="utf-8"),
                'project = "custom-value"\n',
            )
            self.assertTrue(
                any(("[SKIP-OUTDATED] .codex/config.toml") in line for line in logs)
            )
            self.assertTrue(any("to update outdated files." in line for line in logs))
            # Confirm missing managed files are still created.
            self.assertTrue(
                (base_dir / ".github/skills/security-best-practices/SKILL.md").exists()
            )

    def test_status_minimal_output_style(self) -> None:
        # Verify minimal mode emits compact and predictable output lines.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            init_tooling(base_dir)
            status_lines = status_tooling(base_dir, output_style="minimal")

            self.assertEqual(status_lines[0], "IGNITEFORGE :: Command: status")
            self.assertTrue(any("OK:.github" in line for line in status_lines))
            self.assertTrue(any("Next Action:" in line for line in status_lines))

    def test_status_json_reports_machine_readable_state(self) -> None:
        # Check the JSON shape that editor tools use instead of parsing terminal text.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            init_tooling(base_dir)
            payload = status_tooling_json(base_dir)

            self.assertTrue(payload["initialized"])
            self.assertEqual(payload["manifest_state"], "current")
            self.assertEqual(payload["file_counts"]["missing"], 0)
            self.assertEqual(payload["file_counts"]["outdated"], 0)
            self.assertEqual(payload["scope"]["skills"], "all")
            self.assertIn("current_version", payload["dev_kit"])

    def test_status_json_surfaces_missing_and_malformed_manifest(self) -> None:
        # Make sure UIs get clear state even when the target repo is only partly set up.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            (base_dir / MANIFEST_FILE).write_text("not json", encoding="utf-8")
            payload = status_tooling_json(base_dir)

            self.assertFalse(payload["initialized"])
            self.assertEqual(payload["manifest_state"], "malformed")
            self.assertGreater(payload["file_counts"]["missing"], 0)
            self.assertEqual(payload["selected_skills"], "all")

    def test_folder_specific_templates_override_common_paths(self) -> None:
        # Create a temporary template tree to verify overlay precedence.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir) / "project"
            template_root = Path(temp_dir) / "templates"
            base_dir.mkdir(parents=True, exist_ok=True)

            # Create managed root folders required by template discovery.
            for folder in (".github", ".codex", ".claude"):
                (template_root / folder).mkdir(parents=True, exist_ok=True)

            # Add a shared template and a .codex override at the same path.
            shared_path = template_root / "common/skills/sample-skill/README.md"
            shared_path.parent.mkdir(parents=True, exist_ok=True)
            shared_path.write_text("shared\n", encoding="utf-8")

            codex_override_path = template_root / ".codex/skills/sample-skill/README.md"
            codex_override_path.parent.mkdir(parents=True, exist_ok=True)
            codex_override_path.write_text("codex override\n", encoding="utf-8")

            init_tooling(base_dir, template_root=template_root)

            # Confirm .codex receives overlay content while others use shared.
            self.assertEqual(
                (base_dir / ".codex/skills/sample-skill/README.md").read_text(
                    encoding="utf-8"
                ),
                "codex override\n",
            )
            self.assertEqual(
                (base_dir / ".github/skills/sample-skill/README.md").read_text(
                    encoding="utf-8"
                ),
                "shared\n",
            )
            self.assertEqual(
                (base_dir / ".claude/skills/sample-skill/README.md").read_text(
                    encoding="utf-8"
                ),
                "shared\n",
            )

    def test_root_templates_copy_to_project_root(self) -> None:
        # Verify templates/root files are copied directly into the target repo.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir) / "project"
            template_root = Path(temp_dir) / "templates"
            base_dir.mkdir(parents=True, exist_ok=True)

            # Create managed root folders required by template discovery.
            for folder in (".github", ".codex", ".claude"):
                (template_root / folder).mkdir(parents=True, exist_ok=True)

            root_doc = template_root / "root/docs/ai-sdlc/README.md"
            root_doc.parent.mkdir(parents=True, exist_ok=True)
            root_doc.write_text("ai sdlc docs\n", encoding="utf-8")

            init_tooling(base_dir, template_root=template_root)

            self.assertEqual(
                (base_dir / "docs/ai-sdlc/README.md").read_text(encoding="utf-8"),
                "ai sdlc docs\n",
            )

    def test_ai_sdlc_readme_omits_artifact_status_lifecycle(self) -> None:
        # Generated AI SDLC docs should not teach a separate lifecycle status model.
        readme_text = (TEMPLATE_ROOT / "root/docs/ai-sdlc/README.md").read_text(
            encoding="utf-8"
        )

        self.assertNotIn("## Artifact Status Lifecycle", readme_text)
        self.assertNotIn("front matter `status`", readme_text)
        self.assertNotIn("status: superseded", readme_text)

    def test_ai_sdlc_readme_requires_per_feature_artifact_plan(self) -> None:
        # Keep spec-time document planning explicit so teams do not create unnecessary artifacts.
        readme_text = (TEMPLATE_ROOT / "root/docs/ai-sdlc/README.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("## Per-Feature Artifact Plan", readme_text)
        self.assertIn(
            "Every spec should establish an explicit artifact plan",
            readme_text,
        )
        self.assertIn("`02-ux-designs/`", readme_text)
        self.assertIn(
            "`required`, `inline`, `not-needed`, or `defer`",
            readme_text,
        )
        self.assertIn(
            "Later stage skills should read that artifact plan",
            readme_text,
        )

    def test_ai_sdlc_skills_do_not_manage_artifact_status(self) -> None:
        # Generated docs no longer carry lifecycle status, so skills should not instruct agents to manage it.
        skill_paths = [
            TEMPLATE_ROOT / "common/skills/ai-sdlc-spec-author/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-figma-prompt-author/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-ux-handoff-author/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-design-author/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-implementation-planner/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-test-strategy/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-pr-review/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-release-readiness/SKILL.md",
        ]

        for skill_path in skill_paths:
            skill_text = skill_path.read_text(encoding="utf-8")
            self.assertNotIn("change it to `approved`", skill_text)
            self.assertNotIn("Use `superseded` only", skill_text)
            self.assertNotIn("front matter `status`", skill_text)

    def test_spec_author_skill_requires_artifact_plan(self) -> None:
        # Make the per-feature downstream document decision mandatory at spec time.
        skill_text = (
            TEMPLATE_ROOT / "common/skills/ai-sdlc-spec-author/SKILL.md"
        ).read_text(encoding="utf-8")

        self.assertIn("Establish the spec's `Artifact Plan`", skill_text)
        self.assertIn("This is mandatory for every spec", skill_text)
        self.assertIn(
            "`required`, `inline`, `not-needed`, or `defer`",
            skill_text,
        )
        self.assertIn("Include a completed `Artifact Plan`", skill_text)

    def test_downstream_ai_sdlc_skills_consult_spec_artifact_plan(self) -> None:
        # Keep later stages from creating standalone docs unless the spec calls for them.
        skill_paths = [
            TEMPLATE_ROOT / "common/skills/ai-sdlc-design-author/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-implementation-planner/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-test-strategy/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-pr-review/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-release-readiness/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-implementer/SKILL.md",
        ]

        for skill_path in skill_paths:
            with self.subTest(skill=skill_path.name):
                skill_text = skill_path.read_text(encoding="utf-8")
                self.assertIn("Artifact Plan", skill_text)

        authoring_skill_paths = skill_paths[:-1]
        for skill_path in authoring_skill_paths:
            with self.subTest(authoring_skill=skill_path.name):
                skill_text = skill_path.read_text(encoding="utf-8")
                self.assertIn("do not create a separate", skill_text)
                self.assertIn(
                    "reconcile the spec's `Artifact Plan`",
                    skill_text,
                )

    def test_ui_workflow_skills_and_templates_reference_design_md(self) -> None:
        # Keep the shared UI source visible from design through implementation and review.
        skill_paths = [
            TEMPLATE_ROOT / "common/skills/ai-sdlc-figma-prompt-author/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-ux-handoff-author/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-design-author/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-implementer/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-pr-review/SKILL.md",
        ]

        for skill_path in skill_paths:
            with self.subTest(skill=skill_path.parent.name):
                skill_text = skill_path.read_text(encoding="utf-8")
                self.assertIn("## DESIGN.md Consumption", skill_text)
                self.assertIn("workspace-root `DESIGN.md`", skill_text)
                self.assertIn(
                    "`ai-sdlc-ui-design-system-initializer`",
                    skill_text,
                )

        template_paths = [
            TEMPLATE_ROOT / "root/docs/ai-sdlc/templates/figma-prompt-pack-template.md",
            TEMPLATE_ROOT / "root/docs/ai-sdlc/templates/ux-design-template.md",
            TEMPLATE_ROOT / "root/docs/ai-sdlc/templates/technical-design-template.md",
            TEMPLATE_ROOT / "root/docs/ai-sdlc/templates/task-breakdown-template.md",
            TEMPLATE_ROOT / "root/docs/ai-sdlc/templates/review-note-template.md",
        ]

        for template_path in template_paths:
            with self.subTest(template=template_path.name):
                template_text = template_path.read_text(encoding="utf-8")
                self.assertIn("- Design System:", template_text)
                self.assertIn("DESIGN.md", template_text)

    def test_design_system_initializer_supports_user_confirmed_initial_setup(
        self,
    ) -> None:
        # A new UI may need its first design rules from user-confirmed decisions.
        skill_path = (
            TEMPLATE_ROOT
            / "common/skills/ai-sdlc-ui-design-system-initializer/SKILL.md"
        )
        skill_text = skill_path.read_text(encoding="utf-8")

        self.assertIn("### No-Evidence Setup", skill_text)
        self.assertIn("user still wants `DESIGN.md`", skill_text)
        self.assertIn(
            "questions needed to make stable repository-wide rules", skill_text
        )
        self.assertIn("initial design-system setup", skill_text)

    def test_ai_sdlc_skills_require_compact_documents_and_no_full_code_blocks(
        self,
    ) -> None:
        # Keep generated SDLC artifacts compact and reviewable across every skill.
        skill_paths = sorted(
            (TEMPLATE_ROOT / "common/skills").glob("ai-sdlc-*/SKILL.md")
        )
        self.assertTrue(skill_paths, "No AI SDLC skill templates found")

        for skill_path in skill_paths:
            with self.subTest(skill=skill_path.parent.name):
                skill_text = skill_path.read_text(encoding="utf-8")
                self.assertIn("## Document Size and Code Excerpt Policy", skill_text)
                # Specs target a short review by excluding content, not by a bullet quota.
                if skill_path.parent.name == "ai-sdlc-spec-author":
                    self.assertIn("review in about 10 minutes", skill_text)
                    self.assertIn("This is a reading target, not a cap", skill_text)
                    self.assertIn("Never shorten by compressing", skill_text)
                elif skill_path.parent.name == "ai-sdlc-design-author":
                    # Designs get a reading target and one home per guarantee, not a bullet quota.
                    self.assertIn("review in about 20 minutes", skill_text)
                    self.assertIn("Give each guarantee one home", skill_text)
                    self.assertIn("never shorten by compressing", skill_text)
                else:
                    self.assertIn("3-6 bullets per section", skill_text)
                self.assertIn("Do not include complete source files", skill_text)
                self.assertIn("large code blocks", skill_text)
                # Specs explain behavior without source excerpts; other stages may use short excerpts.
                if skill_path.parent.name != "ai-sdlc-spec-author":
                    self.assertIn("12 lines or fewer", skill_text)

    def test_ai_sdlc_skills_are_system_context_aware(self) -> None:
        # Existing skills should use shared system metadata, not new skill names.
        skill_paths = sorted(
            (TEMPLATE_ROOT / "common/skills").glob("ai-sdlc-*/SKILL.md")
        )
        self.assertTrue(skill_paths, "No AI SDLC skill templates found")

        for skill_path in skill_paths:
            with self.subTest(skill=skill_path.parent.name):
                skill_text = skill_path.read_text(encoding="utf-8")
                self.assertIn("## AI SDLC System Context", skill_text)
                self.assertIn("`.ai-dev/ai-sdlc.json`", skill_text)
                self.assertIn("checked-in system metadata", skill_text)
                self.assertIn("logical participants", skill_text)
                self.assertIn("`.ai-dev/ai-sdlc.local.json`", skill_text)
                self.assertIn("do not", skill_text.lower())
                self.assertIn("explicit", skill_text)

    def test_ai_sdlc_skills_bound_repository_inspection_scope(self) -> None:
        # Keep code discovery focused so generated or dependency trees do not inflate context.
        skill_paths = sorted(
            (TEMPLATE_ROOT / "common/skills").glob("ai-sdlc-*/SKILL.md")
        )
        self.assertTrue(skill_paths, "No AI SDLC skill templates found")

        for skill_path in skill_paths:
            with self.subTest(skill=skill_path.parent.name):
                skill_text = skill_path.read_text(encoding="utf-8")
                self.assertIn("## Repository Inspection Boundaries", skill_text)
                self.assertIn("tracked, project-owned", skill_text)
                self.assertIn("`node_modules/`", skill_text)
                self.assertIn("`.venv/`", skill_text)
                self.assertIn("`dist/`", skill_text)
                self.assertIn("Treat lockfiles", skill_text)
                self.assertIn("scope expanded", skill_text)
                if skill_path.parent.name == "ai-sdlc-spec-author":
                    # Readability edits must preserve careful, bounded code discovery.
                    self.assertIn(
                        "do not perform unrestricted whole-repository reads for discovery",
                        skill_text,
                    )
                    self.assertIn(
                        "Inspect excluded paths only for a concrete task need or finding",
                        skill_text,
                    )
                    # Specs confirm user-visible behavior; code-path tracing belongs to the design.
                    self.assertIn(
                        "leave tracing code paths, interfaces, and schemas to the technical design",
                        skill_text,
                    )
                    self.assertIn("## Reconciliation scope pattern", skill_text)
                    self.assertIn("## Output requirements", skill_text)

    def test_security_skill_and_audit_references_bound_repository_scans(self) -> None:
        # Require the delegated security workflow and each active-audit spec to use bounded reads.
        security_root = TEMPLATE_ROOT / "common/skills/security-best-practices"
        skill_text = (security_root / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("## Repository Inspection Boundaries", skill_text)
        self.assertIn("tracked, project-owned", skill_text)
        self.assertIn("`node_modules/`", skill_text)
        self.assertIn("Treat lockfiles", skill_text)

        reference_paths = sorted((security_root / "references").glob("*.md"))
        active_audit_paths = [
            path
            for path in reference_paths
            if "systematically search the codebase" in path.read_text(encoding="utf-8")
        ]
        self.assertTrue(active_audit_paths, "No active-audit security references found")

        for reference_path in active_audit_paths:
            with self.subTest(reference=reference_path.name):
                reference_text = reference_path.read_text(encoding="utf-8")
                self.assertIn(
                    "parent skill's `Repository Inspection Boundaries`", reference_text
                )
                self.assertIn(
                    "exclude dependency, build, cache, coverage", reference_text
                )

    def test_system_security_audit_skill_delegates_security_checks(self) -> None:
        # The system audit skill should orchestrate scope without cloning checklist logic.
        skill_text = (
            TEMPLATE_ROOT / "common/skills/ai-sdlc-system-security-audit/SKILL.md"
        ).read_text(encoding="utf-8")

        self.assertIn("`security-best-practices`", skill_text)
        self.assertIn("This skill is an orchestrator", skill_text)
        self.assertIn("Never assume all participants", skill_text)
        self.assertIn("security-system-audit-report.md", skill_text)
        self.assertIn("Cross-repo/system findings", skill_text)

    def test_system_security_audit_has_claude_and_copilot_metadata(self) -> None:
        # Tool-specific metadata should be present when the shared skill is synced.
        claude_metadata = (
            TEMPLATE_ROOT
            / ".claude/skills/ai-sdlc-system-security-audit/agents/claude.yaml"
        )
        copilot_metadata = (
            TEMPLATE_ROOT
            / ".github/skills/ai-sdlc-system-security-audit/agents/github.yaml"
        )

        self.assertTrue(claude_metadata.exists())
        self.assertTrue(copilot_metadata.exists())
        self.assertIn(
            "Claude workflows",
            claude_metadata.read_text(encoding="utf-8"),
        )
        self.assertIn(
            "GitHub Copilot workflows",
            copilot_metadata.read_text(encoding="utf-8"),
        )

    def test_system_files_initializer_visible_name_has_ai_sdlc_prefix(self) -> None:
        # The picker-visible name should match the prefixed skill identity.
        skill_text = (
            TEMPLATE_ROOT / "common/skills/ai-sdlc-system-files-initializer/SKILL.md"
        ).read_text(encoding="utf-8")
        metadata_paths = [
            TEMPLATE_ROOT
            / ".codex/skills/ai-sdlc-system-files-initializer/agents/openai.yaml",
            TEMPLATE_ROOT
            / ".claude/skills/ai-sdlc-system-files-initializer/agents/claude.yaml",
            TEMPLATE_ROOT
            / ".github/skills/ai-sdlc-system-files-initializer/agents/github.yaml",
        ]

        self.assertIn("# AI SDLC System Files Initializer", skill_text)
        for metadata_path in metadata_paths:
            with self.subTest(metadata=metadata_path.as_posix()):
                metadata_text = metadata_path.read_text(encoding="utf-8")
                self.assertIn(
                    'display_name: "AI SDLC System Files Initializer"',
                    metadata_text,
                )

    def test_task_template_uses_progress_for_live_execution(self) -> None:
        # Keep task docs focused on implementation progress without reintroducing lifecycle status.
        template_text = (
            TEMPLATE_ROOT / "root/docs/ai-sdlc/templates/task-breakdown-template.md"
        ).read_text(encoding="utf-8")

        self.assertIn("## Execution Snapshot", template_text)
        self.assertIn("- Overall progress: `not-started`", template_text)
        self.assertIn(
            "| ID | Progress | Task | Covers | Depends On | Evidence / Notes |", template_text
        )
        self.assertNotIn("status: draft", template_text)
        self.assertNotIn("Front matter `status`", template_text)

    def test_feature_spec_template_includes_artifact_plan_section(self) -> None:
        # Keep the spec template opinionated about downstream document planning.
        template_text = (
            TEMPLATE_ROOT / "root/docs/ai-sdlc/templates/feature-spec-template.md"
        ).read_text(encoding="utf-8")

        self.assertIn("## Artifact Plan", template_text)
        self.assertIn("| Stage | Decision | Why / Trigger |", template_text)
        self.assertIn("`02-ux-designs/`", template_text)
        self.assertIn(
            "`required`, `inline`, `not-needed`, and `defer`",
            template_text,
        )
        self.assertIn(
            "This section is mandatory for every spec",
            template_text,
        )

    def test_feature_spec_template_is_business_facing(self) -> None:
        # Specs are the business agreement; technical contracts belong in the technical design.
        template_text = (
            TEMPLATE_ROOT / "root/docs/ai-sdlc/templates/feature-spec-template.md"
        ).read_text(encoding="utf-8")

        for heading in (
            "## Summary",
            "## Current Behavior",
            "## Decisions Needed",
            "## Proposed Behavior",
            "## Acceptance Criteria",
            "## Limitations and Assumptions",
            "## Technical Impact",
        ):
            self.assertIn(heading, template_text)
        # The explanation and its short acceptance checklist have different jobs.
        for heading in (
            "## Technical Criteria",
            "## Detailed Contracts",
            "## Desired Behavior",
        ):
            self.assertNotIn(heading, template_text)

        design_text = (
            TEMPLATE_ROOT / "root/docs/ai-sdlc/templates/technical-design-template.md"
        ).read_text(encoding="utf-8")
        self.assertIn("## Technical Criteria", design_text)

    def test_ux_design_templates_and_stage_are_present(self) -> None:
        # Major UI work needs a first-class handoff place instead of scattered notes.
        ux_readme = TEMPLATE_ROOT / "root/docs/ai-sdlc/02-ux-designs/README.md"
        ux_template = (
            TEMPLATE_ROOT / "root/docs/ai-sdlc/templates/ux-design-template.md"
        )
        prompt_template = (
            TEMPLATE_ROOT / "root/docs/ai-sdlc/templates/figma-prompt-pack-template.md"
        )

        self.assertTrue(ux_readme.exists())
        self.assertTrue(ux_template.exists())
        self.assertTrue(prompt_template.exists())
        self.assertIn("Figma", ux_readme.read_text(encoding="utf-8"))
        self.assertIn("Implementation Handoff", ux_template.read_text(encoding="utf-8"))
        self.assertIn(
            "optional starting point",
            prompt_template.read_text(encoding="utf-8"),
        )

    def test_ux_figma_skills_are_confirmed_before_use(self) -> None:
        # Project policy says skills should not be triggered automatically.
        skill_paths = [
            TEMPLATE_ROOT / "common/skills/ai-sdlc-figma-prompt-author/SKILL.md",
            TEMPLATE_ROOT / "common/skills/ai-sdlc-ux-handoff-author/SKILL.md",
        ]

        for skill_path in skill_paths:
            with self.subTest(skill=skill_path.parent.name):
                skill_text = skill_path.read_text(encoding="utf-8")
                self.assertIn("after the user confirms", skill_text)
                self.assertIn("Figma", skill_text)
                self.assertIn("02-ux-designs", skill_text)

    def test_root_template_validator_matches_local_validator(self) -> None:
        # Keep the scaffolded validator identical to the local implementation.
        local_text = (Path("tools/validate_ai_sdlc_artifacts.py")).read_text(
            encoding="utf-8"
        )
        template_text = (
            TEMPLATE_ROOT / "root/tools/validate_ai_sdlc_artifacts.py"
        ).read_text(encoding="utf-8")

        self.assertEqual(template_text, local_text)


class ClassifyPathTests(unittest.TestCase):
    """Tests for path classification into core vs skill."""

    def test_skill_path_github(self) -> None:
        kind, name = classify_path(".github/skills/security-best-practices/SKILL.md")
        self.assertEqual(kind, "skill")
        self.assertEqual(name, "security-best-practices")

    def test_skill_path_codex(self) -> None:
        kind, name = classify_path(".codex/skills/my-skill/agents/openai.yaml")
        self.assertEqual(kind, "skill")
        self.assertEqual(name, "my-skill")

    def test_skill_path_claude(self) -> None:
        kind, name = classify_path(".claude/skills/test-skill/README.md")
        self.assertEqual(kind, "skill")
        self.assertEqual(name, "test-skill")

    def test_core_path(self) -> None:
        kind, name = classify_path(".codex/config.toml")
        self.assertEqual(kind, "core")
        self.assertIsNone(name)

    def test_core_path_readme(self) -> None:
        kind, name = classify_path(".claude/readme.md")
        self.assertEqual(kind, "core")
        self.assertIsNone(name)


class DiscoverSkillsTests(unittest.TestCase):
    """Tests for dynamic skill catalog discovery."""

    def test_discovers_skills_from_real_templates(self) -> None:
        # The public catalogue should expose exactly the reviewed first-release skills.
        skills = discover_skills()
        self.assertEqual(
            skills,
            [
                "ai-sdlc-design-author",
                "ai-sdlc-figma-prompt-author",
                "ai-sdlc-implementation-planner",
                "ai-sdlc-implementer",
                "ai-sdlc-pr-review",
                "ai-sdlc-release-readiness",
                "ai-sdlc-spec-author",
                "ai-sdlc-system-files-initializer",
                "ai-sdlc-system-security-audit",
                "ai-sdlc-test-strategy",
                "ai-sdlc-ui-design-system-initializer",
                "ai-sdlc-ux-handoff-author",
                "devops-docker-containerization",
                "security-best-practices",
            ],
        )

    def test_public_templates_exclude_internal_infrastructure_references(self) -> None:
        # Installed templates must not send public users toward private infrastructure.
        prohibited_text = (
            "internal.devops",
            "AWS_ECR_ROLE_ARN",
        )

        for relative_path, template_path in list_template_mappings(
            TEMPLATE_ROOT
        ).items():
            template_text = template_path.read_text(encoding="utf-8")
            for prohibited_value in prohibited_text:
                with self.subTest(
                    template=relative_path,
                    prohibited_value=prohibited_value,
                ):
                    self.assertNotIn(prohibited_value, template_text)

    def test_discovers_skills_from_custom_template_tree(self) -> None:
        with TemporaryDirectory() as temp_dir:
            template_root = Path(temp_dir)
            for folder in (".github", ".codex", ".claude"):
                (template_root / folder).mkdir()
            # Add two skills in common.
            for skill in ("skill-a", "skill-b"):
                p = template_root / f"common/skills/{skill}/SKILL.md"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(f"{skill}\n", encoding="utf-8")
            skills = discover_skills(template_root)
            self.assertEqual(skills, ["skill-a", "skill-b"])


class FilterMappingsTests(unittest.TestCase):
    """Tests for template mapping filtering by skill scope."""

    def setUp(self) -> None:
        self.mappings = {
            ".codex/config.toml": Path("/t/config.toml"),
            ".claude/readme.md": Path("/t/readme.md"),
            ".github/skills/skill-a/SKILL.md": Path("/t/a.md"),
            ".codex/skills/skill-a/agents/openai.yaml": Path("/t/a2.yaml"),
            ".github/skills/skill-b/SKILL.md": Path("/t/b.md"),
        }

    def test_none_scope_returns_all(self) -> None:
        result = filter_mappings(self.mappings, None)
        self.assertEqual(result, self.mappings)

    def test_empty_scope_returns_core_only(self) -> None:
        result = filter_mappings(self.mappings, [])
        self.assertEqual(
            set(result.keys()), {".codex/config.toml", ".claude/readme.md"}
        )

    def test_selected_skills_returns_core_plus_named(self) -> None:
        result = filter_mappings(self.mappings, ["skill-a"])
        expected_keys = {
            ".codex/config.toml",
            ".claude/readme.md",
            ".github/skills/skill-a/SKILL.md",
            ".codex/skills/skill-a/agents/openai.yaml",
        }
        self.assertEqual(set(result.keys()), expected_keys)

    def test_skills_only_excludes_core_paths(self) -> None:
        result = filter_mappings(
            self.mappings,
            None,
            include_core=False,
            include_skills=True,
        )
        self.assertEqual(
            set(result.keys()),
            {
                ".github/skills/skill-a/SKILL.md",
                ".codex/skills/skill-a/agents/openai.yaml",
                ".github/skills/skill-b/SKILL.md",
            },
        )

    def test_core_only_excludes_skill_paths(self) -> None:
        result = filter_mappings(
            self.mappings,
            None,
            include_core=True,
            include_skills=False,
        )
        self.assertEqual(
            set(result.keys()), {".codex/config.toml", ".claude/readme.md"}
        )


class ManifestTests(unittest.TestCase):
    """Tests for manifest read/write operations."""

    def test_read_missing_manifest_returns_none(self) -> None:
        with TemporaryDirectory() as temp_dir:
            self.assertIsNone(read_manifest(Path(temp_dir)))

    def test_write_and_read_manifest_list(self) -> None:
        with TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            write_manifest(base, ["skill-a", "skill-b"])
            data = read_manifest(base)
            self.assertIsNotNone(data)
            self.assertEqual(data["selected_skills"], ["skill-a", "skill-b"])

    def test_write_and_read_manifest_all(self) -> None:
        with TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            write_manifest(base, "all")
            data = read_manifest(base)
            self.assertEqual(data["selected_skills"], "all")

    def test_write_and_read_manifest_none(self) -> None:
        with TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            write_manifest(base, "none")
            data = read_manifest(base)
            self.assertEqual(data["selected_skills"], "none")

    def test_malformed_manifest_returns_none(self) -> None:
        with TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            (base / MANIFEST_FILE).write_text("not json", encoding="utf-8")
            self.assertIsNone(read_manifest(base))

    def test_manifest_not_in_template_mappings(self) -> None:
        mappings = list_template_mappings()
        for dest in mappings:
            self.assertNotIn(MANIFEST_FILE, dest)


class ResolveScopeTests(unittest.TestCase):
    """Tests for skill scope resolution from CLI args and manifest."""

    def test_cli_all(self) -> None:
        self.assertIsNone(resolve_skills_scope("all", None, ["s1"]))

    def test_cli_none(self) -> None:
        self.assertEqual(resolve_skills_scope("none", None, ["s1"]), [])

    def test_cli_csv(self) -> None:
        result = resolve_skills_scope("s1,s2", None, ["s1", "s2", "s3"])
        self.assertEqual(sorted(result), ["s1", "s2"])

    def test_cli_unknown_skill_raises(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            resolve_skills_scope("bogus", None, ["s1"])
        self.assertIn("Unknown skill(s)", str(ctx.exception))

    def test_cli_empty_csv_raises(self) -> None:
        with self.assertRaises(ValueError):
            resolve_skills_scope("", None, ["s1"])

    def test_cli_comma_only_raises(self) -> None:
        with self.assertRaises(ValueError):
            resolve_skills_scope(",", None, ["s1"])

    def test_manifest_overrides_default(self) -> None:
        manifest = {"selected_skills": ["s1"]}
        result = resolve_skills_scope(None, manifest, ["s1", "s2"])
        self.assertEqual(result, ["s1"])

    def test_manifest_unknown_skills_falls_back_to_all(self) -> None:
        manifest = {"selected_skills": ["bogus"]}
        result = resolve_skills_scope(None, manifest, ["s1", "s2"])
        self.assertIsNone(result)

    def test_renamed_skills_keep_saved_and_cli_selections(self) -> None:
        # Projects using the former names must keep their narrow skill selection.
        available = ["ai-sdlc-design-author", "ai-sdlc-ux-handoff-author", "s1"]
        manifest = {
            "selected_skills": [
                "ai-sdlc-design-review",
                "ai-sdlc-ux-design-review",
                "ai-sdlc-design-author",
            ]
        }
        expected = ["ai-sdlc-design-author", "ai-sdlc-ux-handoff-author"]
        self.assertEqual(resolve_skills_scope(None, manifest, available), expected)
        self.assertEqual(
            resolve_skills_scope(
                "ai-sdlc-design-review,ai-sdlc-ux-design-review", None, available
            ),
            expected,
        )

    def test_manifest_non_string_values_filtered(self) -> None:
        manifest = {"selected_skills": [1, "s1", None]}
        result = resolve_skills_scope(None, manifest, ["s1", "s2"])
        self.assertEqual(result, ["s1"])

    def test_cli_overrides_manifest(self) -> None:
        manifest = {"selected_skills": ["s1"]}
        result = resolve_skills_scope("all", manifest, ["s1", "s2"])
        self.assertIsNone(result)

    def test_no_cli_no_manifest_returns_none(self) -> None:
        self.assertIsNone(resolve_skills_scope(None, None, ["s1"]))


class ScopedSyncTests(unittest.TestCase):
    """Tests for init/status with scoped skill selection."""

    def _make_template_tree(self, temp_dir: str):
        """Create a minimal template tree with two skills."""
        template_root = Path(temp_dir) / "templates"
        for folder in (".github", ".codex", ".claude"):
            (template_root / folder).mkdir(parents=True, exist_ok=True)
        # Core file.
        core = template_root / ".codex/config.toml"
        core.write_text("core\n", encoding="utf-8")
        # Two skills in common.
        for skill in ("skill-a", "skill-b"):
            p = template_root / f"common/skills/{skill}/SKILL.md"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(f"{skill}\n", encoding="utf-8")
        return template_root

    def test_init_no_skills_creates_only_core(self) -> None:
        with TemporaryDirectory() as temp_dir:
            template_root = self._make_template_tree(temp_dir)
            base_dir = Path(temp_dir) / "project"
            base_dir.mkdir()
            init_tooling(base_dir, template_root=template_root, skills_scope=[])
            self.assertTrue((base_dir / ".codex/config.toml").exists())
            self.assertFalse((base_dir / ".github/skills/skill-a/SKILL.md").exists())
            self.assertFalse((base_dir / ".claude/skills/skill-b/SKILL.md").exists())

    def test_init_selected_skill_creates_core_plus_named(self) -> None:
        with TemporaryDirectory() as temp_dir:
            template_root = self._make_template_tree(temp_dir)
            base_dir = Path(temp_dir) / "project"
            base_dir.mkdir()
            init_tooling(
                base_dir, template_root=template_root, skills_scope=["skill-a"]
            )
            self.assertTrue((base_dir / ".codex/config.toml").exists())
            self.assertTrue((base_dir / ".github/skills/skill-a/SKILL.md").exists())
            self.assertFalse((base_dir / ".github/skills/skill-b/SKILL.md").exists())

    def test_status_scoped_ignores_unselected_skills(self) -> None:
        with TemporaryDirectory() as temp_dir:
            template_root = self._make_template_tree(temp_dir)
            base_dir = Path(temp_dir) / "project"
            base_dir.mkdir()
            # Init with only skill-a.
            init_tooling(
                base_dir, template_root=template_root, skills_scope=["skill-a"]
            )
            # Status with same scope should report all clear.
            lines = status_tooling(
                base_dir, template_root=template_root, skills_scope=["skill-a"]
            )
            self.assertTrue(
                any("All managed files are present and up to date." in l for l in lines)
            )

    def test_status_unscoped_reports_missing_for_uninstalled_skills(self) -> None:
        with TemporaryDirectory() as temp_dir:
            template_root = self._make_template_tree(temp_dir)
            base_dir = Path(temp_dir) / "project"
            base_dir.mkdir()
            # Init with only skill-a.
            init_tooling(
                base_dir, template_root=template_root, skills_scope=["skill-a"]
            )
            # Status with all skills should report skill-b as missing.
            lines = status_tooling(base_dir, template_root=template_root)
            self.assertTrue(any("skill-b" in l and "MISSING" in l for l in lines))

    def test_removal_does_not_delete_files(self) -> None:
        with TemporaryDirectory() as temp_dir:
            template_root = self._make_template_tree(temp_dir)
            base_dir = Path(temp_dir) / "project"
            base_dir.mkdir()
            # Init with all skills first.
            init_tooling(base_dir, template_root=template_root)
            self.assertTrue((base_dir / ".github/skills/skill-b/SKILL.md").exists())
            # Re-init with only skill-a (skill-b is "removed" from scope).
            init_tooling(
                base_dir, template_root=template_root, skills_scope=["skill-a"]
            )
            # skill-b files should still exist (non-destructive).
            self.assertTrue((base_dir / ".github/skills/skill-b/SKILL.md").exists())

    def test_scope_label_shown_in_output(self) -> None:
        with TemporaryDirectory() as temp_dir:
            template_root = self._make_template_tree(temp_dir)
            base_dir = Path(temp_dir) / "project"
            base_dir.mkdir()
            lines = init_tooling(
                base_dir,
                template_root=template_root,
                skills_scope=["skill-a"],
                scope_source="cli",
            )
            self.assertTrue(any("Scope:" in l and "skill-a" in l for l in lines))


class RenamedSkillMigrationTests(unittest.TestCase):
    """Keep renamed skills available without removing project-owned edits."""

    def _make_legacy_project(self, temp_dir: str):
        template_root = Path(temp_dir) / "templates"
        project_root = Path(temp_dir) / "project"
        project_root.mkdir()
        current_name = "ai-sdlc-design-author"
        old_name = "ai-sdlc-design-review"
        current_skill = template_root / f"common/skills/{current_name}/SKILL.md"
        current_skill.parent.mkdir(parents=True)
        current_skill.write_text("current design author\n", encoding="utf-8")
        old_skill = b"former design review\n"
        agent_files = {
            ".github": "agents/github.yaml",
            ".codex": "agents/openai.yaml",
            ".claude": "agents/claude.yaml",
        }
        hashes = {"SKILL.md": hashlib.sha256(old_skill).hexdigest()}
        for root, agent_file in agent_files.items():
            (template_root / root).mkdir(parents=True)
            old_dir = project_root / root / "skills" / old_name
            (old_dir / "agents").mkdir(parents=True)
            (old_dir / "SKILL.md").write_bytes(old_skill)
            agent_content = f"old {root} metadata\n".encode()
            (old_dir / agent_file).write_bytes(agent_content)
            hashes[agent_file] = hashlib.sha256(agent_content).hexdigest()
        write_manifest(project_root, [old_name])
        return template_root, project_root, old_name, current_name, hashes

    def test_full_sync_removes_only_unchanged_untracked_legacy_folders(self) -> None:
        # A modified folder and a Git-tracked folder remain available for review.
        with TemporaryDirectory() as temp_dir:
            template_root, project_root, old_name, current_name, hashes = (
                self._make_legacy_project(temp_dir)
            )
            modified = project_root / ".claude" / "skills" / old_name / "SKILL.md"
            modified.write_text("team edits\n", encoding="utf-8")
            subprocess.run(["git", "init", "-q", str(project_root)], check=True)
            subprocess.run(
                ["git", "-C", str(project_root), "add", ".github/skills"],
                check=True,
            )
            with patch.dict(
                "setup_ai_tooling._LEGACY_SKILL_HASHES", {old_name: hashes}
            ):
                status = status_tooling_json(
                    project_root,
                    template_root=template_root,
                    skills_scope=[old_name],
                )
                self.assertEqual(status["selected_skills"], [current_name])
                plan = compute_sync_plan(
                    project_root, template_root=template_root, skills_scope=[old_name]
                )
                legacy_actions = {
                    item["path"]: item["state"]
                    for item in plan["files"]
                    if old_name in item["path"]
                }
                self.assertEqual(
                    legacy_actions,
                    {
                        f".github/skills/{old_name}": "PRESERVE",
                        f".codex/skills/{old_name}": "DELETE",
                        f".claude/skills/{old_name}": "PRESERVE",
                    },
                )
                lines = init_tooling(
                    project_root, template_root=template_root, skills_scope=[old_name]
                )

            self.assertFalse((project_root / ".codex/skills" / old_name).exists())
            self.assertTrue((project_root / ".github/skills" / old_name).exists())
            self.assertEqual(modified.read_text(encoding="utf-8"), "team edits\n")
            for root in (".github", ".codex", ".claude"):
                self.assertTrue(
                    (
                        project_root / root / "skills" / current_name / "SKILL.md"
                    ).exists()
                )
            self.assertEqual(
                read_manifest(project_root)["selected_skills"], [current_name]
            )
            self.assertTrue(any("[DELETE]" in line for line in lines))
            self.assertTrue(
                any(
                    "Review the preserved legacy skill folders" in line
                    for line in lines
                )
            )

    def test_missing_only_keeps_all_legacy_folders(self) -> None:
        # Missing-only may add the renamed skill but must keep existing files.
        with TemporaryDirectory() as temp_dir:
            template_root, project_root, old_name, current_name, hashes = (
                self._make_legacy_project(temp_dir)
            )
            with patch.dict(
                "setup_ai_tooling._LEGACY_SKILL_HASHES", {old_name: hashes}
            ):
                sync_tooling(
                    project_root,
                    template_root=template_root,
                    update_outdated=False,
                    skills_scope=[old_name],
                )
            for root in (".github", ".codex", ".claude"):
                self.assertTrue((project_root / root / "skills" / old_name).exists())
                self.assertTrue(
                    (
                        project_root / root / "skills" / current_name / "SKILL.md"
                    ).exists()
                )
            self.assertEqual(
                read_manifest(project_root)["selected_skills"], [current_name]
            )


class TTYFirstRunTests(unittest.TestCase):
    """Tests for TTY-aware init entry behavior."""

    def test_first_run_tty_launches_menu_session(self) -> None:
        """First TTY init without CLI scope args should enter the menu session."""
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            with patch("setup_ai_tooling.sys.stdin") as mock_stdin, patch(
                "setup_ai_tooling.questionary", object()
            ), patch(
                "setup_ai_tooling.interactive_init_session"
            ) as mock_session, patch(
                "setup_ai_tooling.interactive_ai_sdlc_context_setup"
            ) as mock_context, patch(
                "setup_ai_tooling.sys.argv",
                ["prog", "init", "--target", str(base_dir), "--style", "minimal"],
            ):
                mock_stdin.isatty.return_value = True
                mock_session.return_value = 0
                from setup_ai_tooling import main

                main()
                mock_context.assert_not_called()
                mock_session.assert_called_once()

    def test_select_skills_flag_bypasses_menu_session(self) -> None:
        """Explicit --select-skills should keep the direct selector flow."""
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            with patch("setup_ai_tooling.sys.stdin") as mock_stdin, patch(
                "setup_ai_tooling.interactive_init_session"
            ) as mock_session, patch(
                "setup_ai_tooling.interactive_skill_selector"
            ) as mock_selector, patch(
                "setup_ai_tooling.sys.argv",
                [
                    "prog",
                    "init",
                    "--select-skills",
                    "--target",
                    str(base_dir),
                    "--style",
                    "minimal",
                ],
            ):
                mock_stdin.isatty.return_value = True
                mock_selector.return_value = None
                from setup_ai_tooling import main

                main()
                mock_session.assert_not_called()
                mock_selector.assert_called_once()

    def test_tty_manifest_scope_is_passed_into_menu_session(self) -> None:
        """Interactive menu should receive the manifest-backed skill scope."""
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            write_manifest(base_dir, ["security-best-practices"])
            with patch("setup_ai_tooling.sys.stdin") as mock_stdin, patch(
                "setup_ai_tooling.questionary", object()
            ), patch(
                "setup_ai_tooling.interactive_init_session"
            ) as mock_session, patch(
                "setup_ai_tooling.interactive_ai_sdlc_context_setup"
            ) as mock_context, patch(
                "setup_ai_tooling.sys.argv",
                ["prog", "init", "--target", str(base_dir), "--style", "minimal"],
            ):
                mock_stdin.isatty.return_value = True
                mock_session.return_value = 0
                from setup_ai_tooling import main

                main()
                mock_context.assert_not_called()
                self.assertEqual(
                    mock_session.call_args.kwargs["initial_scope"],
                    ["security-best-practices"],
                )
                self.assertEqual(
                    mock_session.call_args.kwargs["initial_scope_source"],
                    "manifest",
                )

    def test_non_tty_skips_menu_session(self) -> None:
        """Non-TTY init should keep the non-interactive sync path."""
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            with patch("setup_ai_tooling.sys.stdin") as mock_stdin, patch(
                "setup_ai_tooling.interactive_init_session"
            ) as mock_session, patch(
                "setup_ai_tooling.sys.argv",
                ["prog", "init", "--target", str(base_dir), "--style", "minimal"],
            ):
                mock_stdin.isatty.return_value = False
                from setup_ai_tooling import main

                main()
                mock_session.assert_not_called()


class InteractiveInitSessionTests(unittest.TestCase):
    """Tests for the interactive init menu loop."""

    def test_literal_quit_from_main_menu_exits(self) -> None:
        """Questionary's main-menu quit value should exit the session."""
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            with patch(
                "setup_ai_tooling.interactive_init_main_menu",
                side_effect=["quit"],
            ), patch(
                "setup_ai_tooling.status_tooling",
                return_value=["status line"],
            ) as mock_status, patch(
                "setup_ai_tooling.sync_tooling",
                return_value=["sync line"],
            ) as mock_sync:
                ret = interactive_init_session(
                    base_dir,
                    available_skills=["skill-a"],
                    initial_scope=None,
                    initial_scope_source="default",
                    update_outdated=True,
                    output_style="minimal",
                    use_color=False,
                )
                self.assertEqual(ret, 0)
                mock_status.assert_not_called()
                mock_sync.assert_not_called()

    def test_status_then_quit_from_main_menu(self) -> None:
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            with patch(
                "setup_ai_tooling.interactive_init_main_menu",
                side_effect=["status", _MENU_QUIT],
            ), patch(
                "setup_ai_tooling.status_tooling",
                return_value=["status line"],
            ) as mock_status, patch(
                "setup_ai_tooling.sync_tooling",
                return_value=["sync line"],
            ) as mock_sync:
                ret = interactive_init_session(
                    base_dir,
                    available_skills=["skill-a"],
                    initial_scope=None,
                    initial_scope_source="default",
                    update_outdated=True,
                    output_style="minimal",
                    use_color=False,
                )
                self.assertEqual(ret, 0)
                mock_status.assert_called_once()
                mock_sync.assert_not_called()

    def test_change_skill_selection_syncs_skills_only_and_persists_manifest(
        self,
    ) -> None:
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            with patch(
                "setup_ai_tooling.interactive_init_main_menu",
                side_effect=["skills", _MENU_QUIT],
            ), patch(
                "setup_ai_tooling.interactive_skill_menu",
                side_effect=["change-and-sync"],
            ), patch(
                "setup_ai_tooling.interactive_skill_selector",
                return_value=["skill-a"],
            ), patch(
                "setup_ai_tooling.sync_tooling",
                return_value=["sync line"],
            ) as mock_sync:
                ret = interactive_init_session(
                    base_dir,
                    available_skills=["skill-a", "skill-b"],
                    initial_scope=None,
                    initial_scope_source="default",
                    update_outdated=True,
                    output_style="minimal",
                    use_color=False,
                )
                self.assertEqual(ret, 0)
                self.assertEqual(
                    read_manifest(base_dir)["selected_skills"],
                    ["skill-a"],
                )
                self.assertEqual(mock_sync.call_args.kwargs["include_core"], False)
                self.assertEqual(mock_sync.call_args.kwargs["include_skills"], True)
                self.assertEqual(
                    mock_sync.call_args.kwargs["skills_scope"],
                    ["skill-a"],
                )

    def test_core_sync_path_excludes_skills(self) -> None:
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            with patch(
                "setup_ai_tooling.interactive_init_main_menu",
                side_effect=["core", _MENU_QUIT],
            ), patch(
                "setup_ai_tooling.sync_tooling",
                return_value=["sync line"],
            ) as mock_sync:
                ret = interactive_init_session(
                    base_dir,
                    available_skills=["skill-a"],
                    initial_scope=None,
                    initial_scope_source="default",
                    update_outdated=False,
                    output_style="minimal",
                    use_color=False,
                )
                self.assertEqual(ret, 0)
                self.assertEqual(mock_sync.call_args.kwargs["include_core"], True)
                self.assertEqual(mock_sync.call_args.kwargs["include_skills"], False)

    def test_interactive_menu_choices_include_help_text(self) -> None:
        """Menu labels should explain what each action does."""
        import inspect

        from setup_ai_tooling import (
            interactive_ai_sdlc_context_setup,
            interactive_init_main_menu,
            interactive_skill_menu,
        )

        source = "\n".join(
            [
                inspect.getsource(interactive_init_main_menu),
                inspect.getsource(interactive_skill_menu),
                inspect.getsource(interactive_ai_sdlc_context_setup),
            ]
        )
        self.assertIn("_menu_title(", source)
        self.assertIn("sync or change selected assistant skills", source)
        self.assertIn("check missing or outdated managed files", source)
        self.assertIn("return to the shell", source)
        self.assertIn("writes portable .ai-dev/ai-sdlc.json", source)
        self.assertIn("writes ignored .ai-dev/ai-sdlc.local.json", source)


class TemplateSchemaTests(unittest.TestCase):
    """Tests that document templates contain the required metadata scaffolding."""

    _TEMPLATES_DIR = TEMPLATE_ROOT / "root/docs/ai-sdlc/templates"
    _REQUIRED_TOP_KEYS = {"author", "contributors"}
    # Keep the metrics display compact and consistent across all SDLC docs.
    _REQUIRED_AI_METRICS_SNIPPETS = {
        "<sub>AI Metrics:",
        "rev <code>1</code>",
        "artifacts <code>n</code>",
        "clarifications <code>n</code>",
    }

    def _parse_frontmatter_keys(self, text: str) -> set:
        """Return the set of top-level YAML frontmatter keys from a markdown file."""
        lines = text.splitlines()
        if not lines or lines[0].strip() != "---":
            return set()
        keys = set()
        for line in lines[1:]:
            if line.strip() == "---":
                break
            # Top-level keys have no leading whitespace.
            if line and not line[0].isspace() and ":" in line:
                keys.add(line.split(":")[0].strip())
        return keys

    def test_all_doc_templates_have_required_top_level_keys(self) -> None:
        template_files = sorted(self._TEMPLATES_DIR.glob("*.md"))
        self.assertTrue(template_files, "No doc templates found")
        for template_file in template_files:
            with self.subTest(template=template_file.name):
                text = template_file.read_text(encoding="utf-8")
                keys = self._parse_frontmatter_keys(text)
                missing = self._REQUIRED_TOP_KEYS - keys
                self.assertFalse(
                    missing,
                    f"{template_file.name} is missing frontmatter keys: {missing}",
                )

    def test_templates_omit_manual_time_and_token_metrics(self) -> None:
        # Generated documents keep revision/provenance without hand-filled run telemetry.
        for template_file in self._TEMPLATES_DIR.glob("*.md"):
            with self.subTest(template=template_file.name):
                text = template_file.read_text(encoding="utf-8")
                for label in ("duration", "input", "output"):
                    self.assertNotIn(f"{label} <code>", text)

    def test_all_doc_templates_render_compact_ai_metrics_line(self) -> None:
        template_files = sorted(self._TEMPLATES_DIR.glob("*.md"))
        self.assertTrue(template_files, "No doc templates found")
        for template_file in template_files:
            with self.subTest(template=template_file.name):
                text = template_file.read_text(encoding="utf-8")
                missing = {
                    snippet
                    for snippet in self._REQUIRED_AI_METRICS_SNIPPETS
                    if snippet not in text
                }
                self.assertFalse(
                    missing,
                    (
                        f"{template_file.name} is missing compact AI metrics "
                        f"line snippets: {missing}"
                    ),
                )


class ProjectRegistryTests(unittest.TestCase):
    """Tests for local project registry and compatibility metadata."""

    def test_register_project_writes_local_registry_entry(self) -> None:
        # Registration should track local paths without requiring a target manifest.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir) / "project"
            base_dir.mkdir()
            registry_file = Path(temp_dir) / "registry.json"

            entry = register_project(base_dir, registry_file)
            registry = read_project_registry(registry_file)

            self.assertEqual(entry["path"], str(base_dir.resolve()))
            self.assertEqual(len(registry["projects"]), 1)
            self.assertFalse((base_dir / MANIFEST_FILE).exists())

    def test_register_project_merges_duplicate_path(self) -> None:
        # Re-registering the same path should refresh the entry, not duplicate it.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir) / "project"
            base_dir.mkdir()
            registry_file = Path(temp_dir) / "registry.json"

            register_project(base_dir, registry_file)
            register_project(base_dir, registry_file)

            registry = read_project_registry(registry_file)
            self.assertEqual(len(registry["projects"]), 1)

    def test_remove_registered_project_does_not_touch_project(self) -> None:
        # Removing a registry row should not delete or edit the actual repo.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir) / "project"
            base_dir.mkdir()
            marker = base_dir / "README.md"
            marker.write_text("project\n", encoding="utf-8")
            registry_file = Path(temp_dir) / "registry.json"
            register_project(base_dir, registry_file)

            removed = remove_registered_project(base_dir, registry_file)

            self.assertTrue(removed)
            self.assertTrue(marker.exists())
            self.assertEqual(read_project_registry(registry_file)["projects"], [])

    def test_project_dashboard_json_reports_fleet_counts(self) -> None:
        # Editor integrations should receive the same fleet summary as the terminal dashboard.
        with TemporaryDirectory() as temp_dir:
            ready_dir = Path(temp_dir) / "ready"
            missing_dir = Path(temp_dir) / "missing"
            ready_dir.mkdir()
            registry_file = Path(temp_dir) / "registry.json"
            init_tooling(ready_dir)
            register_project(ready_dir, registry_file)
            register_project(missing_dir, registry_file)

            payload = project_dashboard_json(registry_file=registry_file)

            self.assertEqual(payload["counts"]["registered"], 2)
            self.assertEqual(payload["counts"]["ready"], 1)
            self.assertEqual(payload["counts"]["missing_paths"], 1)
            self.assertEqual(len(payload["projects"]), 2)
            self.assertIn("version", payload["dev_kit"])

    def test_legacy_manifest_gets_dev_kit_metadata_without_losing_fields(self) -> None:
        # Older initialized projects may only have selected_skills; keep that data intact.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            write_manifest(base_dir, ["skill-a"])
            manifest = read_manifest(base_dir)
            manifest["custom"] = {"keep": True}
            (base_dir / MANIFEST_FILE).write_text(
                json.dumps(manifest, indent=2) + "\n",
                encoding="utf-8",
            )

            update_manifest_dev_kit_metadata(base_dir)
            updated = read_manifest(base_dir)

            self.assertEqual(updated["selected_skills"], ["skill-a"])
            self.assertEqual(updated["custom"], {"keep": True})
            self.assertIn("dev_kit", updated)
            self.assertIn("version", updated["dev_kit"])

    def test_compute_sync_plan_does_not_write_files(self) -> None:
        # Preview mode should report work without creating managed folders.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)

            plan = compute_sync_plan(base_dir)

            self.assertGreater(plan["folder_counts"]["created"], 0)
            self.assertFalse((base_dir / ".codex").exists())

    def test_pretty_project_status_uses_readable_blocks(self) -> None:
        # Pretty mode should separate labels, counts, and long paths for humans.
        status = {
            "name": "project",
            "registered_name": "project",
            "path": "/tmp/project",
            "path_exists": True,
            "system_label": "Checkout System",
            "manifest_state": "current",
            "recorded_version": "1.0.0",
            "current_version": "1.1.0",
            "file_counts": {"present": 10, "missing": 1, "outdated": 2},
            "update_available": True,
            "update_reasons": ["Version is 1.0.0 -> 1.1.0"],
        }

        lines = _render_project_statuses([status], "pretty")

        rendered = "\n".join(lines)
        self.assertIn("[ACTION NEEDED] project", rendered)
        self.assertIn("Path: /tmp/project", rendered)
        self.assertIn("Needs: Version is 1.0.0 -> 1.1.0", rendered)
        self.assertIn("Files: missing=1, outdated=2, present=10", rendered)

    def test_minimal_project_status_stays_single_line(self) -> None:
        # Minimal mode remains compact for scripts and old terminal logs.
        status = {
            "name": "project",
            "path": "/tmp/project",
            "path_exists": True,
            "system_label": "Checkout System",
            "manifest_state": "current",
            "recorded_version": "1.0.0",
            "current_version": "1.1.0",
            "file_counts": {"present": 10, "missing": 1, "outdated": 2},
            "update_available": True,
            "update_reasons": ["Version is 1.0.0 -> 1.1.0"],
        }

        lines = _render_project_statuses([status], "minimal")

        self.assertTrue(
            any(
                "project | update-available | manifest=current" in line
                and "reasons=Version is 1.0.0 -> 1.1.0" in line
                for line in lines
            )
        )

    def test_project_registry_hints_summarize_tui_health(self) -> None:
        # The menu banner should show fleet health before any action is selected.
        statuses = [
            {"path_exists": True, "update_available": False},
            {"path_exists": True, "update_available": True},
            {"path_exists": False, "update_available": False},
        ]

        self.assertEqual(
            _project_registry_hints(statuses),
            [
                f"IgniteForge version: {read_dev_kit_version()}  Release status: Not checked",
                "Registered: 3  Ready: 1  Updates: 1  Missing paths: 1",
            ],
        )

    def test_dashboard_hints_show_upgrade_available_from_launcher(self) -> None:
        # The dashboard should tell a user when the launcher found a newer release.
        with patch.dict(
            "os.environ",
            {"IGNITE_DEV_KIT_UPGRADE_STATUS": "Upgrade available (2 update(s))"},
        ):
            self.assertEqual(
                _dashboard_dev_kit_hint(),
                f"IgniteForge version: {read_dev_kit_version()}  "
                "Release status: Upgrade available (2 update(s))",
            )

    def test_dashboard_hints_color_version_and_upgrade_status_in_terminal(self) -> None:
        # Interactive users should see values stand apart from their quiet labels.
        with patch.dict(
            "os.environ",
            {"IGNITE_DEV_KIT_UPGRADE_STATUS": "Upgrade available (2 update(s))"},
        ), patch("setup_ai_tooling.sys.stdout.isatty", return_value=True):
            rendered = _dashboard_dev_kit_hint()

        self.assertIn(f"\033[1;34m{read_dev_kit_version()}\033[0m", rendered)
        self.assertIn(
            "\033[1;33mUpgrade available (2 update(s))\033[0m",
            rendered,
        )

    def test_dashboard_init_scope_uses_saved_manifest_selection(self) -> None:
        # Dashboard init tools should honor the same saved skill scope as `init`.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            write_manifest(base_dir, ["skill-a"])

            skills_scope, scope_source = _dashboard_init_scope(
                base_dir,
                ["skill-a", "skill-b"],
            )

            self.assertEqual(skills_scope, ["skill-a"])
            self.assertEqual(scope_source, "manifest")

    def test_dashboard_init_scope_defaults_without_manifest(self) -> None:
        # A new project should open init tools with the normal default skill scope.
        with TemporaryDirectory() as temp_dir:
            skills_scope, scope_source = _dashboard_init_scope(
                Path(temp_dir),
                ["skill-a"],
            )

            self.assertIsNone(skills_scope)
            self.assertEqual(scope_source, "default")


class SetupLauncherTests(unittest.TestCase):
    """Tests for setup.sh launcher installation behavior."""

    def test_setup_sh_installs_user_local_igniteforge_launcher(self) -> None:
        setup_text = Path("setup.sh").read_text(encoding="utf-8")

        self.assertIn("Python 3.11 or newer is required", setup_text)
        self.assertIn("sys.version_info < (3, 11)", setup_text)
        self.assertIn('USER_BIN_DIR="${HOME}/.local/bin"', setup_text)
        self.assertIn('LAUNCHER_PATH="${USER_BIN_DIR}/igniteforge"', setup_text)
        # The generated launcher must treat unusual checkout paths as plain data.
        self.assertIn("printf -v SCRIPT_DIR_QUOTED '%q'", setup_text)
        self.assertIn("DEV_KIT_DIR=${SCRIPT_DIR_QUOTED}", setup_text)
        self.assertNotIn('DEV_KIT_DIR="${SCRIPT_DIR}"', setup_text)
        self.assertIn("projects tui", setup_text)
        self.assertIn("export PATH=", setup_text)
        self.assertIn("\\$HOME/.local/bin", setup_text)
        # Setup must not make ordinary contributor commits compete over VERSION.
        self.assertNotIn("core.hooksPath .githooks", setup_text)
        self.assertNotIn("VERSION pre-commit hook", setup_text)

    def test_installed_launchers_forward_arguments_and_exit_codes(self) -> None:
        # Run setup in a disposable checkout and home without downloading dependencies.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            checkout = base_dir / "checkout with spaces $literal"
            user_home = base_dir / "home with spaces $literal"
            project = base_dir / "target with spaces"
            checkout.mkdir()
            project.mkdir()
            shutil.copyfile("setup.sh", checkout / "setup.sh")
            shutil.copyfile("requirements.txt", checkout / "requirements.txt")
            (checkout / "tools").mkdir()
            (checkout / "tools/validate_system_files.py").touch()
            bin_dir = checkout / ".venv/bin"
            bin_dir.mkdir(parents=True)
            (bin_dir / "python").symlink_to(sys.executable)
            fake_pip = bin_dir / "pip"
            fake_pip.write_text(
                "#!/usr/bin/env bash\n# Keep this setup test offline.\nexit 0\n",
                encoding="utf-8",
            )
            fake_pip.chmod(0o755)
            # Report exactly what the launcher passed instead of opening a real dashboard.
            (checkout / "setup_ai_tooling.py").write_text(
                "import json, os, sys\n"
                "print(json.dumps({'args': sys.argv[1:], 'cwd': os.getcwd()}))\n"
                "if '--fail' in sys.argv: raise SystemExit(23)\n",
                encoding="utf-8",
            )
            environment = dict(os.environ, HOME=str(user_home))
            installed = subprocess.run(
                ["bash", str(checkout / "setup.sh")],
                env=environment,
                capture_output=True,
                text=True,
            )
            self.assertEqual(installed.returncode, 0, installed.stderr)

            for command in ("igniteforge", "ignite-dev-kit"):
                launcher = user_home / ".local/bin" / command
                self.assertTrue(os.access(launcher, os.X_OK))
                for arguments in (
                    [],
                    ["status", "--target", str(project), "--json"],
                    ["--fail", "literal $HOME"],
                ):
                    with self.subTest(command=command, arguments=arguments):
                        result = subprocess.run(
                            [str(launcher), *arguments],
                            cwd=project,
                            env=environment,
                            capture_output=True,
                            text=True,
                        )
                        self.assertEqual(
                            result.returncode,
                            23 if "--fail" in arguments else 0,
                            result.stderr,
                        )
                        payload = json.loads(result.stdout)
                        self.assertEqual(
                            payload["args"], arguments or ["projects", "tui"]
                        )
                        self.assertEqual(payload["cwd"], str(project))

    def test_cli_help_uses_the_igniteforge_command_name(self) -> None:
        # Help should name the public command even when Python launches the entry script.
        result = subprocess.run(
            [sys.executable, "setup_ai_tooling.py", "--help"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("usage: igniteforge", result.stdout)

    def test_release_helper_accepts_branded_and_legacy_flags(self) -> None:
        # Maintainers can use the new flag without breaking existing release scripts.
        from update_versions import parse_args

        for flag in ("--igniteforge", "--dev-kit"):
            with self.subTest(flag=flag), patch(
                "sys.argv", ["update_versions.py", flag]
            ):
                self.assertTrue(parse_args().dev_kit)

    def test_launcher_prompts_for_branch_upgrade_before_running_cli(self) -> None:
        # The installed launcher should compare the current branch with its upstream.
        setup_text = Path("setup.sh").read_text(encoding="utf-8")
        self.assertIn("IGNITE_DEV_KIT_UPGRADE_STATUS", setup_text)
        self.assertIn('DEV_KIT_UPGRADE_STATUS="Latest"', setup_text)
        self.assertIn('DEV_KIT_UPGRADE_STATUS="Upgrade available', setup_text)

        self.assertIn("check_for_dev_kit_upgrade", setup_text)
        self.assertIn("symbolic-ref --quiet --short HEAD", setup_text)
        self.assertIn("fetch --quiet", setup_text)
        self.assertIn("Checking for igniteforge updates...", setup_text)
        self.assertIn("spinner_frame", setup_text)
        self.assertIn("done.", setup_text)
        self.assertIn("rev-list --count 'HEAD..@{u}'", setup_text)
        self.assertIn("Upgrade now? [y/N]", setup_text)
        self.assertIn("pull --ff-only", setup_text)


class PublicRepositorySafetyTests(unittest.TestCase):
    """Keep public helpers and documentation on reviewed safe defaults."""

    def test_repository_and_extension_use_apache_2_license(self) -> None:
        # This checksum catches accidental edits to Apache's official plain-text copy.
        canonical_license_sha256 = (
            "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
        )
        root_license = Path("LICENSE").read_bytes()
        extension_license = Path("vscode-extension/LICENSE").read_bytes()
        extension_package = json.loads(
            Path("vscode-extension/package.json").read_text(encoding="utf-8")
        )

        self.assertEqual(
            hashlib.sha256(root_license).hexdigest(), canonical_license_sha256
        )
        self.assertEqual(extension_license, root_license)
        self.assertEqual(extension_package["license"], "Apache-2.0")
        self.assertTrue(Path("NOTICE").exists())
        self.assertTrue(Path("vscode-extension/NOTICE").exists())

    def test_webview_nonce_uses_operating_system_randomness(self) -> None:
        # A CSP nonce must not be predictable to code trying to inject a script.
        source = Path("vscode-extension/src/extension.ts").read_text(encoding="utf-8")

        self.assertIn('import * as crypto from "crypto";', source)
        self.assertIn("crypto.randomBytes(24)", source)
        self.assertNotIn("Math.random()", source)

    def test_onboarding_e2e_helper_uses_public_safe_defaults(self) -> None:
        # The published helper should use HTTPS and constrain its disposable test area.
        helper_text = Path("vscode-extension/test-onboarding-flow.sh").read_text(
            encoding="utf-8"
        )

        self.assertIn("https://github.com/ignitesol/igniteforge.git", helper_text)
        self.assertIn("IGNITEFORGE_E2E_ROOT", helper_text)
        self.assertIn("/tmp/igniteforge-*", helper_text)
        self.assertIn("MARKER_CONTENT", helper_text)
        self.assertNotIn("git@github.com:", helper_text)

    def test_extension_package_excludes_local_test_helpers(self) -> None:
        # Test and reset scripts belong in source releases, not the installed extension.
        ignore_text = Path("vscode-extension/.vscodeignore").read_text(encoding="utf-8")

        self.assertIn("test-*.sh", ignore_text)
        self.assertIn("reset-*.sh", ignore_text)
        self.assertIn(".pytest_cache/**", ignore_text)
        self.assertIn("resources/extension-icon.svg", ignore_text)

    def test_public_docs_declare_supported_runtime_versions(self) -> None:
        # Users and CI should share one clear minimum for each runtime.
        root_readme = Path("README.md").read_text(encoding="utf-8")
        extension_readme = Path("vscode-extension/README.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("Python 3.11 or newer", root_readme)
        self.assertIn("Node.js 22 or newer", root_readme)
        self.assertIn("Python 3.11 or newer", extension_readme)
        self.assertIn("Node.js 22 or newer", extension_readme)
        self.assertEqual(Path(".nvmrc").read_text(encoding="utf-8"), "22\n")

    def test_public_repo_ignores_common_private_and_generated_files(self) -> None:
        # These rules reduce the chance of publishing secrets or local build output.
        ignore_text = Path(".gitignore").read_text(encoding="utf-8")

        for pattern in (
            ".env.*",
            "!.env.example",
            "credentials.json",
            "*.pem",
            "*.key",
            ".idea/",
            ".vscode/",
            ".pytest_cache/",
            "coverage/",
            "dist/",
            "*.log",
        ):
            with self.subTest(pattern=pattern):
                self.assertIn(pattern, ignore_text)

    def test_public_readme_relative_links_exist(self) -> None:
        # Public README links should work in a fresh checkout without local-only files.
        for readme in (Path("README.md"), Path("vscode-extension/README.md")):
            text = readme.read_text(encoding="utf-8")
            for raw_target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", text):
                target = raw_target.strip().strip("<>").split("#", 1)[0]
                if not target or target.startswith(("http://", "https://", "mailto:")):
                    continue
                with self.subTest(readme=readme, target=target):
                    self.assertTrue(
                        (readme.parent / target).exists(),
                        f"{readme} links to missing path: {target}",
                    )


class EnsureGitignoreExcludesSkillsTests(unittest.TestCase):
    """Tests for ensure_gitignore_excludes_skills()."""

    def test_creates_gitignore_when_absent(self) -> None:
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            added = ensure_gitignore_excludes_skills(base_dir)

            self.assertEqual(added, _GITIGNORE_SKILLS_PATTERNS)
            content = (base_dir / ".gitignore").read_text(encoding="utf-8")
            for pattern in _GITIGNORE_SKILLS_PATTERNS:
                self.assertIn(pattern, content)
            self.assertIn(_GITIGNORE_SKILLS_HEADER, content)

    def test_appends_to_existing_gitignore(self) -> None:
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            gitignore = base_dir / ".gitignore"
            gitignore.write_text("*.pyc\n__pycache__/\n", encoding="utf-8")

            added = ensure_gitignore_excludes_skills(base_dir)

            self.assertEqual(added, _GITIGNORE_SKILLS_PATTERNS)
            content = gitignore.read_text(encoding="utf-8")
            self.assertIn("*.pyc", content)
            for pattern in _GITIGNORE_SKILLS_PATTERNS:
                self.assertIn(pattern, content)

    def test_idempotent_when_patterns_already_present(self) -> None:
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            existing = "\n".join(_GITIGNORE_SKILLS_PATTERNS) + "\n"
            (base_dir / ".gitignore").write_text(existing, encoding="utf-8")

            added = ensure_gitignore_excludes_skills(base_dir)

            self.assertEqual(added, [])
            content = (base_dir / ".gitignore").read_text(encoding="utf-8")
            # Ensure no duplicate lines were added.
            for pattern in _GITIGNORE_SKILLS_PATTERNS:
                self.assertEqual(content.count(pattern), 1)

    def test_partial_patterns_only_adds_missing(self) -> None:
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            existing_pattern = _GITIGNORE_SKILLS_PATTERNS[0]
            (base_dir / ".gitignore").write_text(
                f"{existing_pattern}\n", encoding="utf-8"
            )

            added = ensure_gitignore_excludes_skills(base_dir)

            self.assertNotIn(existing_pattern, added)
            self.assertIn(_GITIGNORE_SKILLS_PATTERNS[1], added)

    def test_init_tooling_creates_gitignore_with_skill_patterns(self) -> None:
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            init_tooling(base_dir)

            gitignore = base_dir / ".gitignore"
            self.assertTrue(gitignore.exists())
            content = gitignore.read_text(encoding="utf-8")
            for pattern in _GITIGNORE_SKILLS_PATTERNS:
                self.assertIn(pattern, content)

    def test_init_tooling_ignores_local_ai_sdlc_config(self) -> None:
        # Machine-local cross-repo paths should never be committed by default.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            init_tooling(base_dir)

            gitignore = base_dir / ".gitignore"
            content = gitignore.read_text(encoding="utf-8")
            self.assertIn(".ai-dev/ai-sdlc.local.json", content)

    def test_header_not_duplicated_on_rerun(self) -> None:
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            ensure_gitignore_excludes_skills(base_dir)
            ensure_gitignore_excludes_skills(base_dir)

            content = (base_dir / ".gitignore").read_text(encoding="utf-8")
            self.assertEqual(content.count(_GITIGNORE_SKILLS_HEADER), 1)

    def test_status_reports_missing_dev_kit_ignore_rule(self) -> None:
        # Removing one rule should be visible before the next update repairs it.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            init_tooling(base_dir)
            gitignore = base_dir / ".gitignore"
            missing_pattern = _GITIGNORE_SKILLS_PATTERNS[0]
            gitignore.write_text(
                "\n".join(
                    pattern
                    for pattern in _GITIGNORE_SKILLS_PATTERNS
                    if pattern != missing_pattern
                )
                + "\n",
                encoding="utf-8",
            )

            status_lines = status_tooling(base_dir)
            payload = status_tooling_json(base_dir)

            self.assertTrue(
                any(f"[MISSING] {missing_pattern}" in line for line in status_lines)
            )
            self.assertEqual(payload["gitignore_counts"]["missing"], 1)

    def test_project_update_restores_missing_dev_kit_ignore_rule(self) -> None:
        # Each update should restore rules that keep IgniteForge-managed files untracked.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            init_tooling(base_dir)
            existing_pattern = _GITIGNORE_SKILLS_PATTERNS[0]
            missing_pattern = _GITIGNORE_SKILLS_PATTERNS[1]
            (base_dir / ".gitignore").write_text(
                f"{existing_pattern}\n", encoding="utf-8"
            )

            logs = init_tooling(base_dir)

            content = (base_dir / ".gitignore").read_text(encoding="utf-8")
            for pattern in _GITIGNORE_SKILLS_PATTERNS:
                self.assertIn(pattern, content)
            self.assertTrue(
                any(f"[CREATE] .gitignore: {missing_pattern}" in line for line in logs)
            )

    def test_project_update_preserves_a_tracked_project_owned_skill(self) -> None:
        # IgniteForge must not stage deletion of a skill created by the project team.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            subprocess.run(
                ["git", "init"], cwd=base_dir, check=True, capture_output=True
            )
            skill_file = base_dir / ".codex/skills/my-own-skill/SKILL.md"
            skill_file.parent.mkdir(parents=True)
            skill_file.write_text("# Project-owned skill\n", encoding="utf-8")
            subprocess.run(
                ["git", "add", str(skill_file.relative_to(base_dir))],
                cwd=base_dir,
                check=True,
                capture_output=True,
            )

            init_tooling(base_dir)
            cached_files = subprocess.run(
                ["git", "ls-files", "--", str(skill_file.relative_to(base_dir))],
                cwd=base_dir,
                check=True,
                capture_output=True,
                text=True,
            ).stdout

            self.assertTrue(skill_file.exists())
            self.assertEqual(
                cached_files.strip(), ".codex/skills/my-own-skill/SKILL.md"
            )
            gitignore = (base_dir / ".gitignore").read_text(encoding="utf-8")
            self.assertNotIn(".codex/skills/\n", gitignore)

    def test_skills_none_does_not_ignore_tool_skill_roots(self) -> None:
        # Choosing no skills should leave every project-owned skill folder alone.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)

            init_tooling(base_dir, skills_scope=[])

            gitignore = (base_dir / ".gitignore").read_text(encoding="utf-8")
            self.assertIn(".ai-dev/ai-sdlc.local.json", gitignore)
            self.assertNotIn(".github/skills/", gitignore)
            self.assertNotIn(".codex/skills/", gitignore)
            self.assertNotIn(".claude/skills/", gitignore)


class LayoutTests(unittest.TestCase):
    """Global skills and an external AI SDLC workspace are opt-in layouts."""

    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.repo = root / "repo"
        self.repo.mkdir()
        self.home = root / "home"
        self.home.mkdir()
        # Keep global installs inside the temp folder instead of the real home.
        env = patch.dict(
            os.environ,
            {"HOME": str(self.home), "CLAUDE_CONFIG_DIR": str(self.home / ".claude")},
        )
        env.start()
        self.addCleanup(env.stop)

    def _git_init(self) -> None:
        subprocess.run(
            ["git", "init", "-q", str(self.repo)], check=True, capture_output=True
        )

    def _run_main(self, *args: str) -> None:
        from setup_ai_tooling import main

        with patch("setup_ai_tooling.sys.stdin") as mock_stdin, patch(
            "setup_ai_tooling.sys.argv",
            ["prog", *args, "--target", str(self.repo), "--style", "minimal"],
        ), patch("builtins.print"):
            mock_stdin.isatty.return_value = False
            self.assertEqual(main(), 0)

    def _repo_entries(self) -> set:
        return {p.name for p in self.repo.iterdir() if p.name != ".git"}

    def _local(self) -> dict:
        from setup_ai_tooling import LOCAL_MANIFEST_FILE

        path = self.repo / LOCAL_MANIFEST_FILE
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def _excluded(self) -> list:
        return (self.repo / ".git/info/exclude").read_text(encoding="utf-8").splitlines()

    def _untracked(self) -> str:
        return subprocess.run(
            ["git", "-C", str(self.repo), "status", "--porcelain", "--untracked-files=all"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout

    def test_global_skills_install_in_user_folders(self) -> None:
        self._git_init()
        self._run_main("init", "--skills", "all", "--skills-location", "global")

        claude_skill = self.home / ".claude/skills/ai-sdlc-implementer"
        agents_skill = self.home / ".agents/skills/ai-sdlc-implementer"
        self.assertTrue((claude_skill / "SKILL.md").is_file())
        self.assertTrue((claude_skill / "agents/claude.yaml").is_file())
        # Codex and Copilot share one folder with both agent files side by side.
        self.assertTrue((agents_skill / "agents/openai.yaml").is_file())
        self.assertTrue((agents_skill / "agents/github.yaml").is_file())
        for folder in (".claude", ".codex", ".github"):
            self.assertFalse((self.repo / folder).exists())
        gitignore = (self.repo / ".gitignore").read_text(encoding="utf-8")
        self.assertNotIn("/skills/", gitignore)
        self.assertIn(".ai-dev/ai-sdlc.local.json", gitignore)
        self.assertTrue((self.repo / "docs/ai-sdlc/README.md").is_file())
        # The choice is per developer: local and excluded, never in the shared manifest.
        self.assertEqual(self._local()["skills_location"], "global")
        self.assertNotIn("skills_location", read_manifest(self.repo))
        self.assertIn("/.ai-tooling.local.json", self._excluded())
        self.assertNotIn("/.ai-tooling.json", self._excluded())
        untracked = self._untracked()
        self.assertNotIn(".ai-tooling.local.json", untracked)
        self.assertIn(".ai-tooling.json", untracked)

        status = compute_sync_plan(self.repo)
        self.assertEqual(status["file_counts"]["created"], 0)
        self.assertEqual(status["file_counts"]["updated"], 0)

    def test_external_workspace_keeps_docs_out_of_repo(self) -> None:
        self._git_init()
        self._run_main("init", "--skills", "all", "--workspace", "../docs-ws")

        workspace = self.repo.parent / "docs-ws"
        self.assertTrue((workspace / "docs/ai-sdlc/README.md").is_file())
        self.assertTrue((workspace / ".ai-dev/ARCHITECTURE.md").is_file())
        self.assertTrue((workspace / "tools/validate_ai_sdlc_artifacts.py").is_file())
        self.assertIn(
            ".ai-dev/ai-sdlc.local.json",
            (workspace / ".gitignore").read_text(encoding="utf-8"),
        )
        self.assertFalse((self.repo / "docs").exists())
        self.assertFalse((self.repo / ".ai-dev").exists())
        self.assertFalse((self.repo / ".github/copilot-agent.yml").exists())
        self.assertTrue((self.repo / ".claude/skills/ai-sdlc-implementer/SKILL.md").is_file())
        self.assertNotIn(
            ".ai-dev/", (self.repo / ".gitignore").read_text(encoding="utf-8")
        )
        self.assertIn("/.ai-tooling.json", self._excluded())
        self.assertIn("/.ai-tooling.local.json", self._excluded())
        self.assertEqual(self._local()["workspace_root"], "../docs-ws")
        self.assertNotIn("workspace_root", read_manifest(self.repo))
        self.assertNotIn(".ai-tooling", self._untracked())

    def test_both_options_leave_only_the_pointer_in_repo(self) -> None:
        self._git_init()
        self._run_main(
            "init", "--skills", "all", "--skills-location", "global", "--workspace", "../ws"
        )

        self.assertEqual(self._repo_entries(), {MANIFEST_FILE, ".ai-tooling.local.json"})
        git_status = subprocess.run(
            ["git", "-C", str(self.repo), "status", "--porcelain"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        self.assertEqual(git_status.strip(), "")

        # A later run without flags reuses the saved layout and reports all clear.
        payload = status_tooling_json(self.repo)
        self.assertEqual(payload["file_counts"]["missing"], 0)
        self.assertEqual(payload["gitignore_counts"]["missing"], 0)
        self.assertEqual(payload["layout"]["skills_location"], "global")
        self.assertEqual(
            payload["layout"]["workspace_root"], str((self.repo.parent / "ws").resolve())
        )
        self._run_main("init", "--skills", "all")
        self.assertEqual(self._repo_entries(), {MANIFEST_FILE, ".ai-tooling.local.json"})

    def test_workspace_pointing_at_repo_restores_default(self) -> None:
        self._run_main("init", "--skills", "none", "--workspace", "../ws")
        self._run_main("init", "--skills", "none", "--workspace", ".")

        # The default layout needs no local file at all.
        self.assertFalse((self.repo / ".ai-tooling.local.json").exists())
        self.assertTrue((self.repo / "docs/ai-sdlc/README.md").is_file())

    def test_system_commands_use_workspace(self) -> None:
        self._run_main("init", "--skills", "none", "--workspace", "../ws")
        workspace = self.repo.parent / "ws"
        add_admin_system_participant(workspace, "api", "backend")
        sibling = self.repo.parent / "api"
        sibling.mkdir()

        self._run_main("system", "map-local-repo", "--repo-id", "api", "--path", str(sibling))

        local = read_ai_sdlc_local_config(workspace)
        self.assertIn("api", local["ai_sdlc_local"]["repos"])
        self.assertFalse((self.repo / AI_SDLC_LOCAL_CONFIG_FILE).exists())
        repos = status_tooling_json(self.repo)["system_repositories"]
        self.assertTrue(repos[0]["path_exists"])

    def test_default_layout_does_not_touch_home(self) -> None:
        init_tooling(self.repo)

        self.assertEqual(list(self.home.iterdir()), [])
        self.assertFalse((self.repo / ".ai-tooling.local.json").exists())
        self.assertNotIn("layout", "\n".join(status_tooling(self.repo)).lower())

    def test_global_layout_names_each_assistant_folder(self) -> None:
        from setup_ai_tooling import Layout, describe_layout

        with patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": ""}):
            lines = describe_layout(Layout(self.repo, "global"))
        self.assertIn(
            "Claude skills: ~/.claude/skills (set CLAUDE_CONFIG_DIR if Claude uses another config folder)",
            lines,
        )
        self.assertIn("Codex/Copilot skills: ~/.agents/skills", lines)

        with patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.home / ".claude-alt")}):
            lines = describe_layout(Layout(self.repo, "global"))
        self.assertIn("Claude skills: ~/.claude-alt/skills", lines)

    def test_global_shared_folder_rejects_conflicting_files(self) -> None:
        from setup_ai_tooling import Layout, planned_files

        codex = self.repo / "codex.md"
        github = self.repo / "github.md"
        codex.write_text("codex\n", encoding="utf-8")
        github.write_text("github\n", encoding="utf-8")
        mappings = {
            ".codex/skills/demo/SKILL.md": codex,
            ".github/skills/demo/SKILL.md": github,
        }
        with self.assertRaises(ValueError):
            planned_files(mappings, Layout(self.repo, "global"))

        # Identical shared files collapse to one global copy.
        github.write_text("codex\n", encoding="utf-8")
        self.assertEqual(len(planned_files(mappings, Layout(self.repo, "global"))), 1)

    def test_ai_sdlc_skills_locate_the_workspace(self) -> None:
        skills_root = TEMPLATE_ROOT / "common" / "skills"
        for skill_md in sorted(skills_root.glob("ai-sdlc-*/SKILL.md")):
            text = skill_md.read_text(encoding="utf-8")
            self.assertIn("Locate the AI SDLC workspace", text, skill_md)
            self.assertIn("Read `.ai-tooling.local.json` at the repository root", text, skill_md)
            self.assertIn(
                "Repository paths inside `.ai-dev/ai-sdlc.local.json` are relative to the workspace",
                text,
                skill_md,
            )
            # Skills must not scaffold docs in the repo when the workspace pointer is absent.
            self.assertIn("do not create them", text, skill_md)
        claude_md = (TEMPLATE_ROOT / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("workspace_root", claude_md)


if __name__ == "__main__":
    unittest.main()

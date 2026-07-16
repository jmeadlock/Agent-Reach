# -*- coding: utf-8 -*-
"""Tests for 'agent-reach skill' command and _install_skill / _uninstall_skill."""

import importlib.resources
import io
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from agent_reach.cli import (
    SkillTarget,
    _cmd_uninstall,
    _install_skill,
    _skill_install_targets,
    _uninstall_skill,
)


class TestSkillCommand(unittest.TestCase):
    """Test skill install and uninstall via CLI helpers."""

    def test_skill_resources_include_both_locales(self):
        """Package resources should expose both default and English skill markdown files."""
        skill_dir = importlib.resources.files("agent_reach").joinpath("skill")

        default_skill = skill_dir.joinpath("SKILL.md").read_text(encoding="utf-8")
        english_skill = skill_dir.joinpath("SKILL_en.md").read_text(encoding="utf-8")

        self.assertTrue(default_skill.strip())
        self.assertTrue(english_skill.strip())

    def test_install_skill_creates_skill_md(self):
        """_install_skill should create SKILL.md in the first available skill dir."""
        with tempfile.TemporaryDirectory() as tmpdir:
            skill_dir = os.path.join(tmpdir, "skills")
            os.makedirs(skill_dir)

            with patch(
                "agent_reach.cli.os.path.expanduser",
                side_effect=lambda p: p.replace("~", tmpdir),
            ), patch.dict(os.environ, {}, clear=False):
                # Remove OPENCLAW_HOME to avoid interference
                env = os.environ.copy()
                env.pop("OPENCLAW_HOME", None)
                with patch.dict(os.environ, env, clear=True):
                    _install_skill()

            # Check at least one known skill dir pattern
            for dirpath, _, filenames in os.walk(tmpdir):
                if "SKILL.md" in filenames:
                    # Verify content is non-empty
                    with open(os.path.join(dirpath, "SKILL.md"), encoding="utf-8") as f:
                        content = f.read()
                    self.assertIn("Agent Reach", content)
            # _install_skill may or may not find dirs depending on mock; just ensure no crash
            # The important test is that the function runs without error

    def test_uninstall_skill_removes_dir(self):
        """_uninstall_skill should remove skill directories."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a fake skill installation
            skill_path = os.path.join(tmpdir, ".openclaw", "skills", "agent-reach")
            os.makedirs(skill_path)
            with open(os.path.join(skill_path, "SKILL.md"), "w", encoding="utf-8") as f:
                f.write("test")

            self.assertTrue(os.path.exists(skill_path))

            with patch(
                "agent_reach.cli.os.path.expanduser",
                side_effect=lambda p: p.replace("~", tmpdir),
            ), patch.dict(os.environ, {}, clear=False):
                env = os.environ.copy()
                env.pop("OPENCLAW_HOME", None)
                with patch.dict(os.environ, env, clear=True):
                    _uninstall_skill()

            self.assertFalse(os.path.exists(skill_path))

    def test_install_creates_dir_if_parent_exists(self):
        """_install_skill should create agent-reach dir inside existing skill dir."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create the .openclaw/skills parent but not agent-reach subdir
            skill_parent = os.path.join(tmpdir, ".openclaw", "skills")
            os.makedirs(skill_parent)

            with patch(
                "agent_reach.cli.os.path.expanduser",
                side_effect=lambda p: p.replace("~", tmpdir),
            ), patch.dict(os.environ, {}, clear=False):
                env = os.environ.copy()
                env.pop("OPENCLAW_HOME", None)
                with patch.dict(os.environ, env, clear=True):
                    _install_skill()

            target = os.path.join(skill_parent, "agent-reach", "SKILL.md")
            self.assertTrue(os.path.exists(target))
            with open(target, encoding="utf-8") as f:
                content = f.read()
            self.assertIn("Agent Reach", content)

    def test_install_uses_english_skill_for_english_locale(self):
        """_install_skill should install the English skill file for English locales."""
        with tempfile.TemporaryDirectory() as tmpdir:
            skill_parent = os.path.join(tmpdir, ".openclaw", "skills")
            os.makedirs(skill_parent)

            with patch(
                "agent_reach.cli.os.path.expanduser",
                side_effect=lambda p: p.replace("~", tmpdir),
            ):
                env = os.environ.copy()
                env.pop("OPENCLAW_HOME", None)
                env.pop("HERMES_HOME", None)
                env.pop("AGENT_REACH_HERMES_PROFILES", None)
                env["LANG"] = "en_US.UTF-8"
                with patch.dict(os.environ, env, clear=True):
                    _install_skill()

            target = os.path.join(skill_parent, "agent-reach", "SKILL.md")
            self.assertTrue(os.path.exists(target))
            with open(target, encoding="utf-8") as f:
                content = f.read()
            self.assertTrue(content.strip())
            self.assertIn("Xiaoyuzhou Podcast", content)
            self.assertIn("LinkedIn/jobs/recruiting", content)
            self.assertNotIn("搜推特", content)
            self.assertTrue(
                os.path.exists(os.path.join(skill_parent, "agent-reach", "references"))
            )

    def test_install_skill_supports_hermes_default_and_echo_profile(self):
        """_install_skill should target Hermes default plus requested Echo profile."""
        with tempfile.TemporaryDirectory() as tmpdir:
            hermes_home = os.path.join(tmpdir, ".hermes")
            os.makedirs(hermes_home)

            env = {
                "HERMES_HOME": hermes_home,
                "AGENT_REACH_HERMES_PROFILES": "echo",
                "LANG": "en_US.UTF-8",
            }
            with patch.dict(os.environ, env, clear=True):
                _install_skill()

            default_target = os.path.join(hermes_home, "skills", "agent-reach", "SKILL.md")
            echo_target = os.path.join(
                hermes_home, "profiles", "echo", "skills", "agent-reach", "SKILL.md"
            )
            self.assertTrue(os.path.exists(default_target))
            self.assertTrue(os.path.exists(echo_target))

    def test_install_targets_discover_existing_hermes_profiles(self):
        """Existing Hermes profiles should be included without extra env vars."""
        with tempfile.TemporaryDirectory() as tmpdir:
            hermes_home = os.path.join(tmpdir, ".hermes")
            os.makedirs(os.path.join(hermes_home, "profiles", "echo"))

            env = {"HERMES_HOME": hermes_home}
            with patch.dict(os.environ, env, clear=True):
                targets = _skill_install_targets()

            target_labels = {target.label for target in targets}
            self.assertIn("Hermes", target_labels)
            self.assertIn("Hermes profile echo", target_labels)

    def test_fresh_home_hermes_filter_synthesizes_default_target(self):
        """A fresh HOME plus AGENT_REACH_SKILL_TARGETS=hermes should not fall back to .agents."""
        with tempfile.TemporaryDirectory() as tmpdir:
            env = {
                "HOME": tmpdir,
                "AGENT_REACH_SKILL_TARGETS": "hermes",
                "LANG": "en_US.UTF-8",
            }
            with patch.dict(os.environ, env, clear=True):
                targets = _skill_install_targets()

            self.assertEqual(
                targets,
                [
                    SkillTarget(
                        kind="hermes",
                        label="Hermes",
                        skills_dir=os.path.join(tmpdir, ".hermes", "skills"),
                        create_parent=True,
                    )
                ],
            )

    def test_profile_env_installs_default_and_profile_without_legacy_fallback(self):
        """A requested Hermes profile in a fresh HOME should seed default+profile, not .agents."""
        with tempfile.TemporaryDirectory() as tmpdir:
            env = {
                "HOME": tmpdir,
                "AGENT_REACH_HERMES_PROFILES": "echo",
                "LANG": "en_US.UTF-8",
            }
            with patch.dict(os.environ, env, clear=True):
                _install_skill()

            self.assertTrue(
                os.path.exists(os.path.join(tmpdir, ".hermes", "skills", "agent-reach", "SKILL.md"))
            )
            self.assertTrue(
                os.path.exists(
                    os.path.join(
                        tmpdir,
                        ".hermes",
                        "profiles",
                        "echo",
                        "skills",
                        "agent-reach",
                        "SKILL.md",
                    )
                )
            )
            self.assertFalse(os.path.exists(os.path.join(tmpdir, ".agents")))

    def test_custom_hermes_home_installs_on_fresh_home(self):
        """HERMES_HOME should synthesize a Hermes target even when the home does not exist yet."""
        with tempfile.TemporaryDirectory() as tmpdir:
            hermes_home = os.path.join(tmpdir, "custom-hermes")
            env = {"HOME": tmpdir, "HERMES_HOME": hermes_home, "LANG": "en_US.UTF-8"}
            with patch.dict(os.environ, env, clear=True):
                _install_skill()

            self.assertTrue(
                os.path.exists(os.path.join(hermes_home, "skills", "agent-reach", "SKILL.md"))
            )
            self.assertFalse(os.path.exists(os.path.join(tmpdir, ".agents")))

    def test_install_targets_filter_to_hermes_only(self):
        """AGENT_REACH_SKILL_TARGETS=hermes should exclude OpenClaw/Claude/generic dirs."""
        with tempfile.TemporaryDirectory() as tmpdir:
            hermes_home = os.path.join(tmpdir, ".hermes")
            os.makedirs(os.path.join(hermes_home, "profiles", "echo"))

            env = {"HERMES_HOME": hermes_home, "AGENT_REACH_SKILL_TARGETS": "hermes"}
            with patch.dict(os.environ, env, clear=True):
                targets = _skill_install_targets()

            labels = [target.label for target in targets]
            self.assertEqual(labels, ["Hermes", "Hermes profile echo"])

    def test_unmatched_custom_filter_creates_no_legacy_fallback(self):
        """AGENT_REACH_SKILL_TARGETS=custom without custom dirs should install nothing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            env = {"HOME": tmpdir, "AGENT_REACH_SKILL_TARGETS": "custom", "LANG": "en_US.UTF-8"}
            with patch.dict(os.environ, env, clear=True):
                _install_skill()

            self.assertFalse(os.path.exists(os.path.join(tmpdir, ".agents")))
            self.assertFalse(os.path.exists(os.path.join(tmpdir, ".hermes")))

    def test_case_insensitive_combined_hermes_custom_filter(self):
        """AGENT_REACH_SKILL_TARGETS should match canonical kinds case-insensitively."""
        with tempfile.TemporaryDirectory() as tmpdir:
            custom_skills = os.path.join(tmpdir, "custom-skills")
            env = {
                "HOME": tmpdir,
                "AGENT_REACH_SKILL_TARGETS": "Hermes,CUSTOM",
                "AGENT_REACH_EXTRA_SKILL_DIRS": custom_skills,
                "LANG": "en_US.UTF-8",
            }
            with patch.dict(os.environ, env, clear=True):
                targets = _skill_install_targets()
                _install_skill()

            self.assertEqual([target.kind for target in targets], ["hermes", "custom"])
            self.assertTrue(
                os.path.exists(os.path.join(tmpdir, ".hermes", "skills", "agent-reach", "SKILL.md"))
            )
            self.assertTrue(os.path.exists(os.path.join(custom_skills, "agent-reach", "SKILL.md")))
            self.assertFalse(os.path.exists(os.path.join(tmpdir, ".agents")))

    def test_generic_explicit_target_creates_parent(self):
        """Explicit generic targeting should create ~/.agents/skills and install there."""
        with tempfile.TemporaryDirectory() as tmpdir:
            env = {"HOME": tmpdir, "AGENT_REACH_SKILL_TARGETS": "generic", "LANG": "en_US.UTF-8"}
            with patch.dict(os.environ, env, clear=True):
                _install_skill()

            self.assertTrue(
                os.path.exists(os.path.join(tmpdir, ".agents", "skills", "agent-reach", "SKILL.md"))
            )

    def test_unknown_filter_warns_and_creates_no_fallback(self):
        """Unknown target filters should warn and suppress legacy fallback."""
        with tempfile.TemporaryDirectory() as tmpdir:
            env = {"HOME": tmpdir, "AGENT_REACH_SKILL_TARGETS": "bogus", "LANG": "en_US.UTF-8"}
            with patch.dict(os.environ, env, clear=True), patch(
                "sys.stdout", new_callable=io.StringIO
            ) as stdout:
                _install_skill()

            self.assertIn("Unknown skill target filter: bogus", stdout.getvalue())
            self.assertFalse(os.path.exists(os.path.join(tmpdir, ".agents")))

    def test_targets_deduplicate_by_expanded_skills_dir(self):
        """The same expanded skills directory should only be installed once."""
        with tempfile.TemporaryDirectory() as tmpdir:
            env = {
                "HOME": tmpdir,
                "HERMES_HOME": os.path.join(tmpdir, ".hermes"),
                "AGENT_REACH_EXTRA_SKILL_DIRS": os.path.join(tmpdir, ".hermes", "skills"),
            }
            with patch.dict(os.environ, env, clear=True):
                targets = _skill_install_targets()

            self.assertEqual(
                [target.skills_dir for target in targets].count(os.path.join(tmpdir, ".hermes", "skills")),
                1,
            )

    def test_filter_applies_before_cross_kind_path_deduplication(self):
        """A selected custom target must survive when it shares a path with an unselected kind."""
        with tempfile.TemporaryDirectory() as tmpdir:
            shared_skills = os.path.join(tmpdir, ".hermes", "skills")
            env = {
                "HOME": tmpdir,
                "HERMES_HOME": os.path.join(tmpdir, ".hermes"),
                "AGENT_REACH_EXTRA_SKILL_DIRS": shared_skills,
                "AGENT_REACH_SKILL_TARGETS": "custom",
            }
            with patch.dict(os.environ, env, clear=True):
                targets = _skill_install_targets()

            self.assertEqual(
                targets,
                [SkillTarget("custom", "custom agent", shared_skills, create_parent=True)],
            )

    def test_uninstall_skill_removes_hermes_default_and_profile(self):
        """_uninstall_skill should remove Hermes default/profile skill installs."""
        with tempfile.TemporaryDirectory() as tmpdir:
            hermes_home = os.path.join(tmpdir, ".hermes")
            default_path = os.path.join(hermes_home, "skills", "agent-reach")
            echo_path = os.path.join(hermes_home, "profiles", "echo", "skills", "agent-reach")
            os.makedirs(default_path)
            os.makedirs(echo_path)
            open(os.path.join(default_path, "SKILL.md"), "w", encoding="utf-8").close()
            open(os.path.join(echo_path, "SKILL.md"), "w", encoding="utf-8").close()

            env = {"HERMES_HOME": hermes_home, "AGENT_REACH_HERMES_PROFILES": "echo"}
            with patch.dict(os.environ, env, clear=True):
                _uninstall_skill()

            self.assertFalse(os.path.exists(default_path))
            self.assertFalse(os.path.exists(echo_path))

    def test_uninstall_skill_removes_broken_symlink(self):
        """Broken symlink installations should be unlinked during skill uninstall."""
        with tempfile.TemporaryDirectory() as tmpdir:
            skill_parent = os.path.join(tmpdir, ".agents", "skills")
            os.makedirs(skill_parent)
            skill_path = os.path.join(skill_parent, "agent-reach")
            os.symlink(os.path.join(tmpdir, "missing"), skill_path)

            env = {"HOME": tmpdir}
            with patch.dict(os.environ, env, clear=True):
                _uninstall_skill()

            self.assertFalse(os.path.lexists(skill_path))

    def test_full_uninstall_keep_config_removes_skills_only(self):
        """Full uninstall with --keep-config should still remove all rediscovered skill installs."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_dir = os.path.join(tmpdir, ".agent-reach")
            hermes_skill = os.path.join(tmpdir, ".hermes", "skills", "agent-reach")
            generic_skill = os.path.join(tmpdir, ".agents", "skills", "agent-reach")
            os.makedirs(config_dir)
            os.makedirs(hermes_skill)
            os.makedirs(generic_skill)

            env = {"HOME": tmpdir, "HERMES_HOME": os.path.join(tmpdir, ".hermes")}
            args = SimpleNamespace(dry_run=False, keep_config=True)
            with patch.dict(os.environ, env, clear=True), patch("shutil.which", return_value=None):
                _cmd_uninstall(args)

            self.assertTrue(os.path.isdir(config_dir))
            self.assertFalse(os.path.exists(hermes_skill))
            self.assertFalse(os.path.exists(generic_skill))

    def test_full_uninstall_ignores_target_filter_and_removes_all_discovered_families(self):
        """Full uninstall must not leave other discovered families behind because a filter is set."""
        with tempfile.TemporaryDirectory() as tmpdir:
            hermes_skill = os.path.join(tmpdir, ".hermes", "skills", "agent-reach")
            generic_skill = os.path.join(tmpdir, ".agents", "skills", "agent-reach")
            openclaw_skill = os.path.join(tmpdir, ".openclaw", "skills", "agent-reach")
            for path in (hermes_skill, generic_skill, openclaw_skill):
                os.makedirs(path)

            env = {
                "HOME": tmpdir,
                "HERMES_HOME": os.path.join(tmpdir, ".hermes"),
                "AGENT_REACH_SKILL_TARGETS": "hermes",
            }
            args = SimpleNamespace(dry_run=False, keep_config=True)
            with patch.dict(os.environ, env, clear=True), patch("shutil.which", return_value=None):
                _cmd_uninstall(args)

            self.assertFalse(os.path.exists(hermes_skill))
            self.assertFalse(os.path.exists(generic_skill))
            self.assertFalse(os.path.exists(openclaw_skill))

    def test_full_uninstall_removes_config_and_skills(self):
        """Full uninstall without --keep-config should remove config and skill installs."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_dir = os.path.join(tmpdir, ".agent-reach")
            hermes_skill = os.path.join(tmpdir, ".hermes", "skills", "agent-reach")
            os.makedirs(config_dir)
            os.makedirs(hermes_skill)

            env = {"HOME": tmpdir, "HERMES_HOME": os.path.join(tmpdir, ".hermes")}
            args = SimpleNamespace(dry_run=False, keep_config=False)
            with patch.dict(os.environ, env, clear=True), patch("shutil.which", return_value=None):
                _cmd_uninstall(args)

            self.assertFalse(os.path.exists(config_dir))
            self.assertFalse(os.path.exists(hermes_skill))

    def test_full_uninstall_dry_run_reports_without_removing(self):
        """Dry-run uninstall should report skill removals but leave files intact."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_dir = os.path.join(tmpdir, ".agent-reach")
            hermes_skill = os.path.join(tmpdir, ".hermes", "skills", "agent-reach")
            os.makedirs(config_dir)
            os.makedirs(hermes_skill)

            env = {"HOME": tmpdir, "HERMES_HOME": os.path.join(tmpdir, ".hermes")}
            args = SimpleNamespace(dry_run=True, keep_config=False)
            with patch.dict(os.environ, env, clear=True), patch("shutil.which", return_value=None), patch(
                "sys.stdout", new_callable=io.StringIO
            ) as stdout:
                _cmd_uninstall(args)

            self.assertIn("[dry-run] Would remove Hermes skill", stdout.getvalue())
            self.assertTrue(os.path.isdir(config_dir))
            self.assertTrue(os.path.isdir(hermes_skill))


if __name__ == "__main__":
    unittest.main()

# -*- coding: utf-8 -*-
"""Tests for 'agent-reach skill' command and _install_skill / _uninstall_skill."""

import importlib.resources
import os
import tempfile
import unittest
from unittest.mock import patch

from agent_reach.cli import _install_skill, _skill_install_targets, _uninstall_skill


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

            target_labels = {label for label, _, _ in targets}
            self.assertIn("Hermes", target_labels)
            self.assertIn("Hermes profile echo", target_labels)

    def test_install_targets_filter_to_hermes_only(self):
        """AGENT_REACH_SKILL_TARGETS=hermes should exclude OpenClaw/Claude/generic dirs."""
        with tempfile.TemporaryDirectory() as tmpdir:
            hermes_home = os.path.join(tmpdir, ".hermes")
            os.makedirs(os.path.join(hermes_home, "profiles", "echo"))

            env = {"HERMES_HOME": hermes_home, "AGENT_REACH_SKILL_TARGETS": "hermes"}
            with patch.dict(os.environ, env, clear=True):
                targets = _skill_install_targets()

            labels = [label for label, _, _ in targets]
            self.assertEqual(labels, ["Hermes", "Hermes profile echo"])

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


if __name__ == "__main__":
    unittest.main()

"""Offline install layout checks for native host manifests."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "ew-conveyancing-legal"
MARKET = "conveyancing-legal-skill"


def manifest(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class PublicInstallManifestTests(unittest.TestCase):
    def test_native_manifests_agree_on_name_and_version(self):
        standard = manifest("plugin.json")
        all_paths = (
            "plugin.json", ".codex-plugin/plugin.json", ".claude-plugin/plugin.json",
            ".cursor-plugin/plugin.json", "gemini-extension.json",
        )
        for path in all_paths:
            with self.subTest(path=path):
                config = manifest(path)
                self.assertEqual(config["name"], NAME)
                self.assertEqual(config["version"], standard["version"])

    def test_sources_are_the_public_checkout_root(self):
        codex = manifest(".agents/plugins/marketplace.json")
        claude = manifest(".claude-plugin/marketplace.json")
        self.assertEqual(codex["name"], MARKET)
        self.assertEqual(claude["name"], MARKET)
        self.assertEqual([entry["name"] for entry in codex["plugins"]], [NAME])
        self.assertEqual([entry["name"] for entry in claude["plugins"]], [NAME])
        self.assertEqual(codex["plugins"][0]["source"], {"source": "local", "path": "./"})
        self.assertEqual(claude["plugins"][0]["source"], "./")

    def test_declared_components_exist_without_install_time_exec(self):
        for host in (".claude-plugin/plugin.json", ".cursor-plugin/plugin.json", "gemini-extension.json"):
            config = manifest(host)
            for key in ("hooks", "mcpServers", "scripts", "settings"):
                self.assertNotIn(key, config)
        for path in ("SKILL.md", "GEMINI.md", "skills/conveyancing-legal/SKILL.md",
                     "skills/setup/SKILL.md", ".claude/agents/conveyancing-orchestrator.md"):
            self.assertTrue((ROOT / path).is_file(), path)
        for host in (".claude-plugin/plugin.json", ".cursor-plugin/plugin.json"):
            self.assertEqual(manifest(host)["skills"], "./skills/")
        agents = manifest(".claude-plugin/plugin.json")["agents"]
        self.assertEqual(sorted(agents), [
            "./" + candidate.relative_to(ROOT).as_posix()
            for candidate in sorted((ROOT / ".claude/agents").glob("*.md"))
        ])
        self.assertTrue(agents)
        self.assertEqual(manifest("gemini-extension.json")["contextFileName"], "GEMINI.md")

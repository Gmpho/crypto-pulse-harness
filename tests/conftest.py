"""Shared pytest fixtures.

Keeps the test suite from mutating tracked repository files: ``SkillMemoryManager``
defaults to ``SKILL.md`` in the repo root, so every test instantiates it against
a per-test temporary file instead.
"""

import pytest


@pytest.fixture(autouse=True)
def _isolate_skill_memory(tmp_path, monkeypatch):
    from crypto_pulse.context import skill_memory

    target = tmp_path / "SKILL.md"
    original_init = skill_memory.SkillMemoryManager.__init__

    def _init(self, skill_file_path: str | None = None):
        original_init(self, str(skill_file_path or target))

    monkeypatch.setattr(skill_memory.SkillMemoryManager, "__init__", _init)
    yield

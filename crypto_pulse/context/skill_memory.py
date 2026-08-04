"""SKILL.md Dynamic Memory Injection Module."""

import logging
from pathlib import Path

# Maximum auto-appended heuristic bullet lines. Keeps the dynamic-memory file
# bounded so it doesn't grow unboundedly (one line per loop) and the first
# ``read_skill_context()`` slice stays meaningful for prompt injection.
MAX_HEURISTIC_LINES = 25


class SkillMemoryManager:
    """Manages reading and updating SKILL.md dynamic memory files.

    Allows the agent to persist learned market heuristics (e.g. liquidity nuances,
    slippage traps) across long execution loops without bloating short-term chat context.
    """

    def __init__(self, skill_file_path: str = "SKILL.md"):
        self.skill_path = Path(skill_file_path)
        self._ensure_skill_file()

    def _ensure_skill_file(self) -> None:
        """Initializes default SKILL.md file if it does not exist."""
        if not self.skill_path.exists():
            default_content = (
                "---\n"
                "name: crypto-trading-heuristics\n"
                "description: Self-learned market heuristics and execution rules for Crypto Pulse 2026.\n"
                "---\n\n"
                "# Learned Market Heuristics & Execution SOPs\n\n"
                "## 1. High Volatility Guardrails\n"
                "- Avoid market orders when 24h volume spikes > 200% above moving average.\n"
                "- Prefer limit orders with 0.2% offset from current bid/ask.\n\n"
                "## 2. Token Allocation Rules\n"
                "- Never exceed $200 per order regardless of confidence score.\n"
                "- Verify order book depth before submitting buy signals.\n"
            )
            try:
                self.skill_path.write_text(default_content, encoding="utf-8")
            except Exception as e:
                logging.error(f"Failed to create default SKILL.md: {e}")

    def read_skill_context(self) -> str:
        """Reads the SKILL.md contents to inject into static system prompts."""
        try:
            if self.skill_path.exists():
                return self.skill_path.read_text(encoding="utf-8")
        except Exception as e:
            logging.error(f"Failed to read SKILL.md: {e}")
        return "No learned SKILL.md memory available."

    def _is_static_line(self, line: str) -> bool:
        """Heuristic lines are auto-appended bullets; everything else is static content."""
        stripped = line.strip()
        return not (stripped.startswith("- [") and "]" in stripped)

    def append_heuristic(self, category: str, heuristic: str) -> bool:
        """Appends a newly learned execution heuristic to SKILL.md.

        Deduplicates exact repeats and prunes the oldest auto-appended bullets
        once ``MAX_HEURISTIC_LINES`` is exceeded, so the file stays bounded.
        """
        try:
            heuristic = heuristic.strip()
            if not heuristic:
                return False
            content = self.read_skill_context()
            lines = content.splitlines()

            # Skip if an identical bullet already exists.
            new_bullet = f"- [{category}] {heuristic}"
            if any(l.strip() == new_bullet for l in lines):
                return False

            # Split static prefix from auto-appended bullets, keep a bounded window.
            static = [l for l in lines if self._is_static_line(l)]
            bullets = [l for l in lines if not self._is_static_line(l)]

            # Rebuild static prefix preserving original blank-line structure as
            # best we can: drop trailing blanks, keep the body, add a blank spacer.
            while static and static[-1].strip() == "":
                static.pop()
            while bullets and bullets[0].strip() == "":
                bullets.pop(0)

            bullets = bullets[-(MAX_HEURISTIC_LINES - 1):] if bullets else []
            bullets.append(new_bullet)

            updated = "\n".join(static) + "\n\n" + "\n".join(bullets) + "\n"
            self.skill_path.write_text(updated, encoding="utf-8")
            logging.info(f"Appended new heuristic to SKILL.md: [{category}] {heuristic}")
            return True
        except Exception as e:
            logging.error(f"Failed to update SKILL.md: {e}")
            return False

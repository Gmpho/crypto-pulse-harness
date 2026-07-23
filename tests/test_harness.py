"""Unit tests for AI DevOps Harness."""

import pytest
from crypto_pulse.devops.harness import LoopHarness


def test_loop_harness_step_limit():
    harness = LoopHarness(max_steps=3)
    assert harness.increment_step() is True
    assert harness.increment_step() is True
    assert harness.increment_step() is True
    assert harness.increment_step() is False  # 4th step exceeds max_steps (3)
    assert harness.is_kill_switched is True
    assert "Step count limit" in harness.halt_reason


def test_loop_harness_token_budget():
    harness = LoopHarness(max_steps=10, max_token_budget=1000)
    assert harness.increment_step(tokens_used=600) is True
    assert harness.increment_step(tokens_used=500) is False  # 1100 > 1000
    assert harness.is_kill_switched is True
    assert "Token budget" in harness.halt_reason


def test_loop_harness_cost_budget():
    harness = LoopHarness(max_steps=10, max_cost_budget_usd=0.05)
    assert harness.increment_step(cost_usd=0.03) is True
    assert harness.increment_step(cost_usd=0.03) is False  # 0.06 > 0.05
    assert harness.is_kill_switched is True
    assert "cost budget" in harness.halt_reason

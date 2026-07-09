"""Tests for the rate limiter (deterministic via a fake clock)."""

from __future__ import annotations

import pytest

from hostile_scanner.utils import rate_limiter as rl_mod
from hostile_scanner.utils.rate_limiter import NoopRateLimiter, RateLimiter, RateLimiters


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def time(self) -> float:
        return self.now

    def advance(self, dt: float = 1.0) -> None:
        self.now += dt


@pytest.fixture
def clock(monkeypatch) -> FakeClock:
    fake = FakeClock()
    monkeypatch.setattr(rl_mod, "time", fake)
    return fake


@pytest.fixture(autouse=True)
def reset_singleton():
    if hasattr(RateLimiters, "_instance"):
        del RateLimiters._instance
    yield
    if hasattr(RateLimiters, "_instance"):
        del RateLimiters._instance


def test_count_one_blocks_until_interval_elapses(clock):
    limiter = RateLimiter(interval=10, count=1)
    assert limiter.check() is True
    assert limiter.check() is False
    clock.advance(11)
    assert limiter.check() is True


def test_count_two_allows_burst_then_blocks(clock):
    limiter = RateLimiter(interval=10, count=2)
    assert limiter.check() is True
    assert limiter.check() is True
    assert limiter.check() is False
    clock.advance(11)
    assert limiter.check() is True


def test_noop_always_true(clock):
    limiter = NoopRateLimiter()
    assert all(limiter.check() for _ in range(5))


def test_registry_configure_and_get(clock):
    RateLimiters.configure_limiter("save", interval=5)
    limiter = RateLimiters.get_limiter("save")
    assert isinstance(limiter, RateLimiter)
    assert limiter.check() is True
    assert limiter.check() is False


def test_registry_zero_interval_is_noop(clock):
    RateLimiters.configure_limiter("off", interval=0)
    assert isinstance(RateLimiters.get_limiter("off"), NoopRateLimiter)


def test_registry_unknown_key_creates_default(clock):
    assert isinstance(RateLimiters.get_limiter("never-configured"), RateLimiter)


def test_registry_is_singleton():
    assert RateLimiters.get_instance() is RateLimiters.get_instance()

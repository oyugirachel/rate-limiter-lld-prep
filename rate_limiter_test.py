import time
import pytest
import rate_limiter as rl

class DummyTime:
    def __init__(self, start: int = 0) -> None:
        self._t = start

    def time(self) -> int:
        return self._t

    def advance(self, sec: int) -> int:
        self._t += sec
        return self._t


@pytest.fixture
def dummy_time(monkeypatch) -> DummyTime:
    dt = DummyTime()
    monkeypatch.setattr(time, "time", dt.time)
    return dt


@pytest.mark.parametrize(
    "limiter_cls",
    [
        rl.FixedWindowLimiter,
        rl.SlidingWindowLimiter,
        rl.TokenBucketLimiter,
        rl.LeakyBucketLimiter,
    ],
)
def test_basic_rate_limiting(limiter_cls, dummy_time) -> None:
    cfg = rl.RateLimiterConfig.RateLimiterConfigBuilder().set_limit(2).set_window_size(5).build()
    limiter = limiter_cls(cfg)

    client = "x"
    assert limiter.allow_request(client) is True
    assert limiter.allow_request(client) is True
    assert limiter.allow_request(client) is False

    # advance time past window
    dummy_time.advance(6)
    assert limiter.allow_request(client) is True
    assert limiter.allow_request(client) is True
    assert limiter.allow_request(client) is False


def test_token_bucket_refill(monkeypatch, dummy_time) -> None:
    cfg = rl.RateLimiterConfig.RateLimiterConfigBuilder().set_limit(1).set_window_size(10).build()
    limiter = rl.TokenBucketLimiter(cfg)
    client = "y"
    assert limiter.allow_request(client) is True
    assert limiter.allow_request(client) is False
    dummy_time.advance(1)
    assert limiter.allow_request(client) is True


def test_leaky_bucket_ordering(dummy_time) -> None:
    cfg = rl.RateLimiterConfig.RateLimiterConfigBuilder().set_limit(1).set_window_size(5).build()
    limiter = rl.LeakyBucketLimiter(cfg)
    client = "z"
    assert limiter.allow_request(client) is True
    assert limiter.allow_request(client) is False
    dummy_time.advance(6)
    assert limiter.allow_request(client) is True


def test_logging_decorator(capfd, dummy_time) -> None:
    cfg = rl.RateLimiterConfig.RateLimiterConfigBuilder().set_limit(1).set_window_size(5).build()
    base = rl.FixedWindowLimiter(cfg)
    logger = rl.Logger()
    decorated = rl.LoggingDecorator(base, logger)
    client = "u"
    assert decorated.allow_request(client) is True
    assert decorated.allow_request(client) is False
    captured = capfd.readouterr()
    assert "Rate limit exceeded for: u" in captured.out

def test_request_command_prints(capfd, dummy_time) -> None:
    cfg = rl.RateLimiterConfig.RateLimiterConfigBuilder().set_limit(1).set_window_size(1).build()
    limiter = rl.FixedWindowLimiter(cfg)
    cmd = rl.RequestCommand(limiter, "a")
    cmd.execute()
    cmd.execute() 
    out = capfd.readouterr().out
    assert "Request for a Allowed" in out
    assert "Request for a Denied" in out

def test_rate_limiter_manager_singleton() -> None:
    m1 = rl.RateLimiterManager.get_instance()
    m2 = rl.RateLimiterManager.get_instance()
    assert m1 is m2
    cfg = rl.RateLimiterConfig.RateLimiterConfigBuilder().set_limit(1).set_window_size(1).build()
    limiter = rl.FixedWindowLimiter(cfg)
    m1.set_limiter(limiter)
    assert m2.get_limiter() is limiter

def test_factory_returns_none_for_unknown() -> None:
    cfg = rl.RateLimiterConfig.RateLimiterConfigBuilder().set_limit(1).set_window_size(1).build()
    assert rl.RateLimiterFactory.create_limiter("UNKNOWN", cfg) is None
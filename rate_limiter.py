from __future__ import annotations
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Optional, Deque
############################################################
# OBSERVER PATTERN
############################################################


class Observer:

    def update(self, message: str) -> None:
        pass


class Logger(Observer):
    def update(self, message: str) -> None:
        print(f"[LOG]: {message}")


############################################################
# BUILDER PATTERN
############################################################

@dataclass
class RateLimiterConfig:
    limit: Optional[int] = None
    window_size: Optional[int] = None

    class RateLimiterConfigBuilder:
        def __init__(self) -> None:
            self.config: RateLimiterConfig = RateLimiterConfig()

        def set_limit(self, limit: int) -> "RateLimiterConfig.RateLimiterConfigBuilder":
            self.config.limit = limit
            return self

        def set_window_size(self, window: int) -> "RateLimiterConfig.RateLimiterConfigBuilder":
            self.config.window_size = window
            return self

        def build(self) -> RateLimiterConfig:
            return self.config


############################################################
# TEMPLATE METHOD PATTERN
############################################################

class BaseRateLimiter:

    def __init__(self, config: RateLimiterConfig) -> None:
        self.config: RateLimiterConfig = config

    def allow_request(self, client_id: str) -> bool:
        return self.process(client_id)

    def process(self, client_id: str) -> bool:
        raise NotImplementedError


############################################################
# STRATEGY PATTERN (Rate Limiter Algorithms)
############################################################

class FixedWindowLimiter(BaseRateLimiter):

    def __init__(self, config: RateLimiterConfig) -> None:
        super().__init__(config)
        # client -> (count, timestamp)
        self.counter: dict[str, tuple[int, int]] = {}

    def process(self, client_id: str) -> bool:
        now = int(time.time())

        count, last_time = self.counter.get(client_id, (0, 0))

        if last_time + self.config.window_size <= now:
            self.counter[client_id] = (1, now)
            return True

        if count < self.config.limit:
            self.counter[client_id] = (count + 1, last_time)
            return True

        # reached limit
        return False


class SlidingWindowLimiter(BaseRateLimiter):

    def __init__(self, config: RateLimiterConfig) -> None:
        super().__init__(config)
        self.logs: dict[str, list[int]] = defaultdict(list)

    def process(self, client_id: str) -> bool:
        now = int(time.time())
        timestamps = self.logs[client_id]

    # remove expired
        timestamps[:] = [
            t for t in timestamps
            if t > now - self.config.window_size
        ]

        if len(timestamps) < self.config.limit:
            timestamps.append(now)
            return True

        return False


class TokenBucketLimiter(BaseRateLimiter):

    @dataclass
    class Bucket:
        tokens: int = 0
        last_refill: Optional[int] = None

    def __init__(self, config: RateLimiterConfig) -> None:
        super().__init__(config)
        self.buckets: dict[str, TokenBucketLimiter.Bucket] = defaultdict(
            self.Bucket)

    def process(self, client_id: str) -> bool:
        now = int(time.time())
        bucket = self.buckets[client_id]

        # initialize bucket on first use
        if bucket.last_refill is None:
            bucket.tokens = self.config.limit
            bucket.last_refill = now

        # refill based on elapsed time
        refill = now - bucket.last_refill
        if refill > 0:
            bucket.tokens = min(
                self.config.limit,
                bucket.tokens + refill
            )
            bucket.last_refill = now

        if bucket.tokens > 0:
            bucket.tokens -= 1
            return True

        return False


class LeakyBucketLimiter(BaseRateLimiter):

    def __init__(self, config: RateLimiterConfig) -> None:
        super().__init__(config)
        self.buckets: dict[str, Deque[int]] = defaultdict(deque)

    def process(self, client_id: str) -> bool:
        now = int(time.time())
        queue = self.buckets[client_id]

        # expire old entries
        while queue and queue[0] <= now - self.config.window_size:
            queue.popleft()

        if len(queue) < self.config.limit:
            queue.append(now)
            return True

        return False


############################################################
# FACTORY PATTERN
############################################################

class RateLimiterFactory:

    @staticmethod
    def create_limiter(type_name: str, config: RateLimiterConfig) -> Optional[BaseRateLimiter]:

        if type_name == "FIXED":
            return FixedWindowLimiter(config)

        if type_name == "SLIDING":
            return SlidingWindowLimiter(config)

        if type_name == "TOKEN":
            return TokenBucketLimiter(config)

        if type_name == "LEAKY":
            return LeakyBucketLimiter(config)

        return None


############################################################
# DECORATOR PATTERN
############################################################

class RateLimiterDecorator(BaseRateLimiter):

    def __init__(self, limiter: BaseRateLimiter) -> None:
        super().__init__(limiter.config)
        self.limiter: BaseRateLimiter = limiter


class LoggingDecorator(RateLimiterDecorator):

    def __init__(self, limiter: BaseRateLimiter, observer: Observer) -> None:
        super().__init__(limiter)
        self.observer: Observer = observer

    def process(self, client_id: str) -> bool:

        allowed = self.limiter.allow_request(client_id)

        if not allowed:
            self.observer.update(
                f"Rate limit exceeded for: {client_id}"
            )

        return allowed


############################################################
# COMMAND PATTERN
############################################################

class RequestCommand:

    def __init__(self, limiter: BaseRateLimiter, client_id: str) -> None:
        self.limiter: BaseRateLimiter = limiter
        self.client_id: str = client_id

    def execute(self) -> None:

        allowed = self.limiter.allow_request(self.client_id)

        print(
            f"Request for {self.client_id} "
            f"{'Allowed' if allowed else 'Denied'}"
        )


############################################################
# SINGLETON
############################################################

class RateLimiterManager:

    _instance: Optional["RateLimiterManager"] = None

    def __init__(self) -> None:
        self.limiter: Optional[BaseRateLimiter] = None

    @classmethod
    def get_instance(cls) -> "RateLimiterManager":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def set_limiter(self, limiter: BaseRateLimiter) -> None:
        self.limiter = limiter

    def get_limiter(self) -> Optional[BaseRateLimiter]:
        return self.limiter


############################################################
# MAIN
############################################################

if __name__ == "__main__":

    config = (
        RateLimiterConfig.RateLimiterConfigBuilder()
        .set_limit(3)
        .set_window_size(10)
        .build()
    )

    limiter = RateLimiterFactory.create_limiter("SLIDING", config)

    logger = Logger()

    decorated_limiter = LoggingDecorator(limiter, logger)

    manager = RateLimiterManager.get_instance()
    manager.set_limiter(decorated_limiter)

    client = "clientA"

    for _ in range(5):

        cmd = RequestCommand(
            manager.get_limiter(),
            client
        )

        cmd.execute()

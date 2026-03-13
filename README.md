# Rate Limiter System - LLD Interview Preparation

## Table of Contents

1. [Overview](#overview)
2. [System Design](#system-design)
3. [Rate Limiting Algorithms](#rate-limiting-algorithms)
4. [Design Patterns Used](#design-patterns-used)
5. [Functional Requirements](#functional-requirements)
6. [Non-Functional Requirements](#non-functional-requirements)
7. [Concurrency & Multithreading](#concurrency--multithreading)
8. [Algorithm Tradeoffs](#algorithm-tradeoffs)
9. [Project Structure](#project-structure)

---

## Overview

A **Rate Limiter** is a critical system component that controls the rate of requests a user/client can make to an API or service within a specified time window. It prevents system overload, protects against abuse, and ensures fair resource allocation across clients.

### Real-World Use Cases:

- **API Gateways**: Limiting API calls per user (e.g., 100 requests/minute)
- **DDoS Protection**: Throttling suspicious traffic patterns
- **Resource Management**: Preventing database connection exhaustion
- **Fair Usage**: Ensuring all users get equal access to shared resources

---

## System Design

### Architecture Overview

```
Client A ──┐
           │
Client B ──┤──> Rate Limiter ──> Backend Service
           │
Client C ──┘
```

The rate limiter acts as a middleware that intercepts requests and decides whether to allow or deny them based on the client's historical request pattern.

---

## Rate Limiting Algorithms

### 1. **Fixed Window Limiter**

#### How It Works:

- Divides time into fixed intervals (windows)
- Counts requests within each window
- Resets counter when the window expires

#### Implementation:

#### Pseudocode:

```python
def process(client_id, now):
    count, last_time = get_counter(client_id)
    if last_time + window_size <= now:
        # New window
        counter[client_id] = (1, now)
        return ALLOW
    elif count < limit:
        counter[client_id] = (count + 1, last_time)
        return ALLOW
    else:
        return DENY
```

#### Pros:

- ✅ **Simple to implement** - minimal logic
- ✅ **Memory efficient** - only stores count and timestamp
- ✅ **Fast** - O(1) lookup time

#### Cons:

- ❌ **Burst at boundaries** - all requests can happen at window boundaries
    ```
    Window: [0-10s]     [10-20s]
           [X X X X X X] [X X X X X X] ← 10 requests in 1 second!
    ```

---

### 2. **Sliding Window Limiter**

#### How It Works:

- Maintains a rolling window of fixed size
- Removes expired timestamps as new requests come in
- More accurate than fixed window

#### Implementation:

```python
Current time: 15s, window size: 10s
Timestamps: [10, 11, 12, 14] ← only these count (> 5s)
            [5 is expired]
```

#### Pseudocode:

```python
def process(client_id, now):
    timestamps = logs[client_id]
    # Remove expired
    timestamps = [t for t in timestamps if t > now - window_size]

    if len(timestamps) < limit:
        timestamps.append(now)
        return ALLOW
    else:
        return DENY
```

#### Pros:

- ✅ **Accurate** - no boundary burst issues
- ✅ **Fair** - enforces strict rate limiting
- ✅ **Better than fixed window** - follows the spirit of rate limiting

#### Cons:

- ❌ **Memory overhead** - stores all request timestamps
- ❌ **Higher latency** - O(n) to clean expired entries
- ❌ **Not scalable** - problematic for high-frequency clients

---

### 3. **Token Bucket Limiter**

#### How It Works:

- Tokens are added at a fixed rate (refill rate)
- Each request consumes 1 token
- Bucket has a maximum capacity
- Requests allowed only if tokens > 0

#### Implementation:

```
Refill rate: 2 tokens/sec, Capacity: 5
Time: 0s    1s    2s    3s    4s
      [5]→[5]→[5]→[5]→[5]
         -1  -1  -1  -1  -1  (requests consume tokens)
```

#### Pseudocode:

```python
def process(client_id, now):
    bucket = buckets[client_id]

    # Initialize on first use
    if bucket.last_refill is None:
        bucket.tokens = capacity
        bucket.last_refill = now

    # Refill based on elapsed time
    elapsed = now - bucket.last_refill
    bucket.tokens = min(capacity, bucket.tokens + elapsed)
    bucket.last_refill = now

    if bucket.tokens > 0:
        bucket.tokens -= 1
        return ALLOW
    else:
        return DENY
```

#### Pros:

- ✅ **Allows controlled bursts** - can process excess tokens
- ✅ **Smooth traffic** - natural token refill
- ✅ **Flexible** - can support different refill rates per client

#### Cons:

- ❌ **Burst vulnerability** - attacker can accumulate tokens then flood
- ❌ **Perception issues** - unpredictable when tokens will refill

---

### 4. **Leaky Bucket Limiter**

#### How It Works:

- Requests are added to a queue (bucket)
- Requests are processed (leaked) at a constant rate
- Queue has a maximum size
- New requests rejected if queue is full

#### Implementation:

```
Processing rate: 1 req/sec, Bucket size: 3
Time: 0s    1s      2s      3s
      [R]→ []  →  [R]  →  []
```

#### Pseudocode:

```python
def process(client_id, now):
    queue = buckets[client_id]

    # Remove processed requests (older than window)
    while queue and queue[0] <= now - window_size:
        queue.popleft()

    # Add new request if queue not full
    if len(queue) < limit:
        queue.append(now)
        return ALLOW
    else:
        return DENY
```

#### Pros:

- ✅ **Smoothest output** - constant processing rate
- ✅ **FIFO fairness** - first come, first served
- ✅ **Predictable** - know exactly when request will be processed

#### Cons:

- ❌ **Implementation overhead** - needs queue management
- ❌ **Storage** - stores all queued requests
- ❌ **Outdated requests** - might process stale requests from queue

---

## Design Patterns Used

### Design Pattern Table

| Pattern                     | Purpose                                   | Use Case in Code                          | Pros                                           | Cons                                           |
| --------------------------- | ----------------------------------------- | ----------------------------------------- | ---------------------------------------------- | ---------------------------------------------- |
| **Observer Pattern**        | Decouple notification logic               | `Logger` observes rate limit violations   | Loose coupling, easy to add multiple observers | Extra indirection, harder to debug             |
| **Builder Pattern**         | Complex object construction               | `RateLimiterConfigBuilder` creates config | Clean API, immutable results                   | More boilerplate code                          |
| **Template Method Pattern** | Define algorithm skeleton                 | `BaseRateLimiter.process()` subclassed    | Enforces interface, DRY principle              | Less flexible, vertical coupling               |
| **Strategy Pattern**        | Swap algorithms at runtime                | Different limiter implementations         | Easy to switch algorithms, testable            | Multiple classes, increased complexity         |
| **Factory Pattern**         | Create objects without specifying classes | `RateLimiterFactory.create_limiter()`     | Centralized creation, easy to extend           | Extra abstraction layer                        |
| **Decorator Pattern**       | Add behavior to objects                   | `LoggingDecorator` wraps limiter          | Composable, follows Open/Closed Principle      | Order matters, can get complex                 |
| **Singleton Pattern**       | Single global instance                    | `RateLimiterManager`                      | Single point of access, resource efficient     | Global state (harder to test), not thread-safe |
| **Command Pattern**         | Encapsulate requests as objects           | `RequestCommand` wraps request logic      | Decouples requester from executor              | Extra objects, more memory overhead            |

---

## Functional Requirements

### 1. **Request Limiting**

- **Requirement**: Limit number of requests per client per time window
- **Example**: User can make max 100 requests per minute
- **Implementation**: Count requests, deny when limit reached

### 2. **Per-Client Isolation**

- **Requirement**: Manager separate rate limits for each client/user
- **Example**: User A has limit of 10 req/s, User B has limit of 20 req/s
- **Implementation**: Use `client_id` as key in counter/bucket

### 3. **Dynamic Algorithm Switching**

- **Requirement**: Switch between different algorithms without code changes
- **Example**: Use Fixed Window for API, Token Bucket for background jobs
- **Implementation**: Factory pattern with config-driven selection

### 4. **Allow/Deny Decision**

- **Requirement**: Return clear boolean decision (allow=True, deny=False)
- **Example**: `if limiter.allow_request(client_id): process() else: reject()`
- **Implementation**: `process()` returns bool

### 5. **Configurable Limits**

- **Requirement**: Customize limit and window_size per instance
- **Example**: Different limits for different API endpoints
- **Implementation**: `RateLimiterConfig` with builder pattern

### 6. **Failure Notification**

- **Requirement**: Log or alert when requests are denied
- **Example**: Send alert when user exceeds limit
- **Implementation**: Observer pattern with `Logger`

### 7. **Request Metadata**

- **Requirement**: Identify requests by client_id (user, IP, API key, etc.)
- **Example**: Could be "user:123" or "ip:192.168.1.1"
- **Implementation**: Accept `client_id` parameter

---

## Non-Functional Requirements

### 1. **Performance**

- **Requirement**: Low latency (~microseconds) per request decision
- **Trade-off**: Use in-memory data structures
- **Challenge**: Scaling to millions of unique clients

### 2. **Memory Efficiency**

- **Requirement**: Minimize memory footprint per client
- **Trade-off**: Fixed Window uses least memory, Sliding Window uses most
- **Strategy**: Implement cleanup/expiration of old entries

### 3. **Accuracy**

- **Requirement**: Precisely enforce the rate limit (no significant over/under counting)
- **Best**: Sliding Window, Leaky Bucket
- **Acceptable**: Token Bucket
- **Worst**: Fixed Window (burst at boundaries)

### 4. **Scalability**

- **Requirement**: Support millions of concurrent clients
- **Challenge**: Distributed rate limiting needed (not covered in basic LLD)
- **Solution**: Use distributed cache (Redis) in production

### 5. **Availability**

- **Requirement**: Rate limiter never crashes (graceful degradation)
- **Strategy**: If limiter fails, allow all requests (fail-open)
- **Trade-off**: Potential DDoS if limiter fails, but service stays up

### 6. **Thread Safety**

- **Requirement**: Safe under concurrent requests from multiple threads
- **Challenge**: All current implementations are NOT thread-safe
- **Solution**: Add locks or use thread-safe primitives (see Concurrency section)

---

## Concurrency & Multithreading

### Problem Statement

In a multi-threaded environment, **Race Conditions** occur when multiple threads access shared data (counters, buckets, timestamps) simultaneously.

### Example Race Condition

```python
# Shared counter
counter[client_id] = 0

# Thread A
count = counter[client_id]  # Read: 0
# Context switch...

# Thread B
count = counter[client_id]  # Read: 0
counter[client_id] = 1      # Write: 1
# Context switch back...

# Thread A
counter[client_id] = 1      # Write: 1 (lost update!)

# Both threads read 0, but counter should be 2
```

### Issues in Current Implementation

1. **Fixed Window Limiter**

    ```python
    # NOT atomic!
    count, last_time = self.counter.get(client_id, (0, 0))  # Read
    self.counter[client_id] = (count + 1, last_time)        # Write
    ```

2. **Sliding Window Limiter**

    ```python
    # List mutation not thread-safe!
    timestamps[:] = [t for t in timestamps if t > now - window_size]
    timestamps.append(now)  # Can lose timestamps
    ```

3. **Token Bucket Limiter**
    ```python
    # Multiple operations, not atomic!
    bucket.tokens = min(...)  # Read-modify-write
    bucket.last_refill = now
    bucket.tokens -= 1
    ```

### Solutions

#### Solution 1: **Locks (Mutex)**

```python
from threading import Lock

class ThreadSafeFixedWindowLimiter:
    def __init__(self, config):
        self.lock = Lock()
        self.counter = {}

    def process(self, client_id):
        with self.lock:  # Acquire lock
            now = int(time.time())
            count, last_time = self.counter.get(client_id, (0, 0))
            if last_time + self.config.window_size <= now:
                self.counter[client_id] = (1, now)
                return True
            # ... rest of logic
        # Lock automatically released
```

**Pros**: Simple, correct
**Cons**: Global lock causes contention, limits parallelism

#### Solution 2: **Per-Client Locks**

```python
from collections import defaultdict
from threading import Lock

class ThreadSafePerClientLimiter:
    def __init__(self, config):
        self.locks = defaultdict(Lock)  # Lock per client
        self.counter = {}

    def process(self, client_id):
        with self.locks[client_id]:  # Only lock this client
            # ... your logic
```

**Pros**: Fine-grained locking, better parallelism
**Cons**: More locks, more memory, potential deadlock

#### Solution 3: **Atomic Operations**

```python
from threading import Condition
from queue import Queue

class AtomicTokenBucket:
    def __init__(self, config):
        self.condition = Condition()  # Atomic lock + wait/notify
        self.buckets = defaultdict(self.Bucket)

    def process(self, client_id):
        with self.condition:
            bucket = self.buckets[client_id]
            # Atomic check-and-update
            if bucket.tokens > 0:
                bucket.tokens -= 1
                return True
            else:
                return False
```

**Pros**: Can notify waiting threads, fine-grained control
**Cons**: More complex, error-prone

#### Solution 4: **Thread-Safe Data Structures**

```python
from queue import Queue
from threading import RLock

class ThreadSafeLeakyBucket:
    def __init__(self, config):
        self.buckets = defaultdict(Queue)  # Queue is thread-safe!

    def process(self, client_id):
        queue = self.buckets[client_id]
        # Queue operations are atomic
        if queue.qsize() < self.config.limit:
            queue.put(int(time.time()))
            return True
        return False
```

**Pros**: Built-in thread safety, no manual locks
**Cons**: Limited functionality, overhead of thread-safe primitives

#### Solution 5: **Lock-Free with CAS (Compare-And-Swap)**

```python
# For truly high-performance systems
# Use lock-free algorithms (advanced)
# Example: Atomic counters in Java
# Python doesn't have built-in CAS, requires ctypes or libraries
```

### Recommended Approach

```python
from threading import RLock

class ProductionRateLimiter(BaseRateLimiter):
    def __init__(self, config):
        super().__init__(config)
        self.lock = RLock()  # Reentrant lock (can acquire multiple times)
        self.counter = {}

    def process(self, client_id: str) -> bool:
        with self.lock:
            # All operations here are atomic
            now = int(time.time())
            count, last_time = self.counter.get(client_id, (0, 0))

            if last_time + self.config.window_size <= now:
                self.counter[client_id] = (1, now)
                return True

            if count < self.config.limit:
                self.counter[client_id] = (count + 1, last_time)
                return True

            return False
```

### Why Distributed Systems Need Different Approach

In **distributed systems** (multiple servers), even locks don't work!

```
Server A                  Server B
┌──────────────┐        ┌──────────────┐
│ Lock A: OK   │        │ Lock B: OK   │
│ counter=1    │        │ counter=1    │
└──────────────┘        └──────────────┘
       ↓                      ↓
    Local memory            Local memory
    TOTAL: 2 (wrong! should be 2, but actually is at global level)
```

**Solution**: Use distributed locks (Redis, Zookeeper) or atomic operations on shared store.

---

## Algorithm Tradeoffs

### Comparison Table

| Metric                | Fixed Window    | Sliding Window | Token Bucket               | Leaky Bucket |
| --------------------- | --------------- | -------------- | -------------------------- | ------------ |
| **Memory Usage**      | 🟢 Minimal      | 🔴 High        | 🟡 Medium                  | 🟡 Medium    |
| **Latency**           | 🟢 O(1)         | 🔴 O(n)        | 🟢 O(1)                    | 🟡 O(1-n)    |
| **Burst Handling**    | 🔴 Allows burst | 🟢 No burst    | 🟡 Allows controlled burst | 🟢 No burst  |
| **Accuracy**          | 🔴 Poor         | 🟢 Excellent   | 🟡 Good                    | 🟢 Excellent |
| **Simplicity**        | 🟢 Very Simple  | 🟡 Medium      | 🟡 Medium                  | 🟡 Medium    |
| **Fair Distribution** | 🟡 No           | 🟢 Yes         | 🟡 No                      | 🟢 Yes       |
| **Production Ready**  | 🔴 No           | 🟡 Yes\*       | 🟢 Yes                     | 🟢 Yes       |

\*With distribution system

### When to Use Which

| Algorithm          | Use Case                                                                          |
| ------------------ | --------------------------------------------------------------------------------- |
| **Fixed Window**   | Simple prototyping, non-critical limits, educational purpose                      |
| **Sliding Window** | Accurate rate limiting when accuracy matters most, small number of clients        |
| **Token Bucket**   | API rate limiting (allows burst), microservice throttling, variable rate limiting |
| **Leaky Bucket**   | Consistent output rate required, background job processing, traffic smoothing     |

### Example Scenarios

**Scenario 1: API Gateway**

```
Requirement: Max 1000 requests/minute per user, but can spike to 2000
Solution: Token Bucket (allows flexibility, smooth refill)
```

**Scenario 2: Database Protection**

```
Requirement: Exactly 100 DB queries per minute, no bursts
Solution: Leaky Bucket (strict constant rate)
```

**Scenario 3: Payment API**

```
Requirement: Max 50 transactions/hour, very strict
Solution: Sliding Window (no boundary bursts, accurate)
```

---

## Project Structure

```
rate_limiter/
├── README.md                    # This file
├── rate_limiter.py             # Main implementation
│   ├── Observer Pattern
│   │   ├── Observer            # Abstract observer
│   │   └── Logger              # Concrete observer
│   ├── Builder Pattern
│   │   ├── RateLimiterConfig   # Configuration dataclass
│   │   └── RateLimiterConfigBuilder
│   ├── Template Method Pattern
│   │   └── BaseRateLimiter     # Abstract base class
│   ├── Strategy Pattern
│   │   ├── FixedWindowLimiter
│   │   ├── SlidingWindowLimiter
│   │   ├── TokenBucketLimiter
│   │   └── LeakyBucketLimiter
│   ├── Factory Pattern
│   │   └── RateLimiterFactory
│   ├── Decorator Pattern
│   │   ├── RateLimiterDecorator
│   │   └── LoggingDecorator
│   ├── Command Pattern
│   │   └── RequestCommand
│   └── Singleton Pattern
│       └── RateLimiterManager
│
├── rate_limiter_test.py        # Unit tests
│   ├── test_basic_rate_limiting
│   ├── test_token_bucket_refill
│   ├── test_leaky_bucket_ordering
│   ├── test_logging_decorator
│   ├── test_request_command_prints
│   ├── test_rate_limiter_manager_singleton
│   └── test_factory_returns_none_for_unknown
│
└── __pycache__/               # Python cache
```

---

## Key Concepts for Interview

### 1. **Problem Definition**

"Design a rate limiter system that limits requests per client within a time window"

### 2. **Clarifying Questions**

- How many concurrent clients? (thousands, millions?)
- Is this single-machine or distributed?
- What's the acceptable accuracy? (±5%, exact?)
- Is burst traffic allowed?
- How to identify clients? (user ID, IP, API key?)

### 3. **System Design Approach**

1. Define functional and non-functional requirements
2. Propose multiple algorithms with tradeoffs
3. Discuss design patterns for extensibility
4. Address concurrency and thread safety
5. Consider scalability to millions of clients
6. Discuss caching and distributed solutions

### 4. **Implementation Complexity**

**Easy**: Fixed Window (simple logic, easy to understand)
**Medium**: Sliding Window, Token Bucket (require careful timestamp management)
**Hard**: Leaky Bucket, Distributed Rate Limiting (queue management, distributed consensus)

### 5. **Testing Strategy**

- Unit tests for each algorithm
- Test boundary conditions (exact at limit)
- Test concurrent access (race conditions)
- Test with different window sizes and limits

---

## Extensions & Production Considerations

### Not Covered in This LLD

1. **Distributed Rate Limiting**
    - Use Redis with Lua scripts for atomic operations
    - Use distributed locks (Zookeeper)
    - Implement a rate limiting service

2. **Advanced Algorithms**
    - Hierarchical Token Bucket (fair queueing)
    - Weighted Fair Queueing (WFQ)
    - Deficit Round Robin (DRR)

3. **Monitoring & Metrics**
    - Track rejection rate
    - Monitor latency per algorithm
    - Alert on unusual patterns

4. **Configuration**
    - Dynamic limit adjustment
    - Per-user, per-endpoint, per-region limits
    - A/B testing different algorithms

5. **Failure Handling**
    - Graceful degradation
    - Circuit breaker pattern
    - Fallback strategies

---

## Conclusion

This rate limiter system serves as an excellent foundation for understanding:

- How real systems control resource usage
- Design patterns in action
- Algorithm selection tradeoffs
- Concurrency challenges in systems design
- Scalability considerations

Use this as a reference for **System Design interviews**, particularly for:

- **Amazon, Google, Meta**: Core backend interview
- **Stripe, Uber**: Payment/API scaling interviews
- **Netflix, Airbnb**: Infrastructure interviews

---

## References & Further Reading

### Books

- "System Design Interview" - Alex Xu
- "Designing Data-Intensive Applications" - Martin Kleppmann
- "Concurrency in Action" - Anthony Williams

### Research Papers

- "The Token Bucket Algorithm" - IEEE
- "Fair Queueing Algorithms" - Research papers

### Tools & Libraries

- **Redis**: For distributed rate limiting
- **Guava RateLimiter**: Java implementation reference
- **Stripe Rate Limiter**: Production example

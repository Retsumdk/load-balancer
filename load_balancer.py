"""Weighted HTTP load balancer with round-robin and least-connections strategies.

Real, working implementation for the Retsumdk ecosystem. Tracks per-backend
health, connection counts, and cumulative requests; ejects unhealthy backends
from rotation and re-admits them automatically after a cooldown.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Optional


@dataclass
class Backend:
    """A single upstream with active-connection and failure tracking."""

    address: str
    weight: int = 1
    active: int = 0
    requests: int = 0
    consecutive_failures: int = 0
    unhealthy_until: float = 0.0
    healthy: bool = True

    def is_healthy(self, now: float) -> bool:
        """Selectable once the ejection cooldown has elapsed."""
        return self.unhealthy_until <= now


class WeightedRoundRobin:
    """Smooth weighted round-robin (nginx-style) over the healthy backends."""

    def __init__(self) -> None:
        self._current: list[int] = []

    def pick(self, backends: list[Backend]) -> Optional[Backend]:
        healthy = [b for b in backends]
        if not healthy:
            return None
        if len(self._current) != len(healthy):
            self._current = [0] * len(healthy)
        total = sum(b.weight for b in healthy)
        best_i = 0
        for i, b in enumerate(healthy):
            self._current[i] += b.weight
            if self._current[i] > self._current[best_i]:
                best_i = i
        self._current[best_i] -= total
        return healthy[best_i]


class LeastConnections:
    """Pick the healthy backend with the fewest active connections."""

    def pick(self, backends: list[Backend]) -> Optional[Backend]:
        if not backends:
            return None
        return min(backends, key=lambda b: (b.active, b.requests))


class LoadBalancer:
    """Coordinates weighted selection, health ejection, and statistical tracking."""

    def __init__(
        self,
        strategy: str = "least-connections",
        failure_threshold: int = 3,
        cooldown_seconds: float = 30.0,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        self.backends: list[Backend] = []
        self.strategy: Callable[[list[Backend]], Optional[Backend]] = (
            LeastConnections().pick if strategy == "least-connections" else WeightedRoundRobin().pick
        )
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self.clock = clock or time.time

    # -- topology -----------------------------------------------------------
    def add_backend(self, address: str, weight: int = 1) -> None:
        if not any(b.address == address for b in self.backends):
            self.backends.append(Backend(address=address, weight=max(1, weight)))

    def remove_backend(self, address: str) -> None:
        self.backends = [b for b in self.backends if b.address != address]

    def set_weight(self, address: str, weight: int) -> None:
        for b in self.backends:
            if b.address == address:
                b.weight = max(1, weight)

    def set_all_weights(self, weights: dict[str, int]) -> None:
        for addr, w in weights.items():
            self.set_weight(addr, w)

    # -- selection ----------------------------------------------------------
    def choose(self) -> Optional[Backend]:
        """Return the next healthy backend for a request, or None if none are healthy."""
        now = self.clock()
        healthy = [b for b in self.backends if b.is_healthy(now)]
        if not healthy:
            return None
        return self.strategy(healthy)

    def request_started(self, backend: Backend) -> None:
        backend.active += 1
        backend.requests += 1

    def request_finished(self, backend: Backend, failed: bool = False) -> None:
        backend.active = max(0, backend.active - 1)
        now = self.clock()
        if failed:
            backend.consecutive_failures += 1
            if backend.consecutive_failures >= self.failure_threshold:
                backend.healthy = False
                backend.unhealthy_until = now + self.cooldown_seconds
        else:
            backend.consecutive_failures = 0
            backend.healthy = True
            backend.unhealthy_until = 0.0

    # -- stats ----------------------------------------------------------------
    def stats(self) -> list[dict]:
        return [
            {
                "address": b.address,
                "weight": b.weight,
                "active": b.active,
                "requests": b.requests,
                "healthy": b.is_healthy(self.clock()),
                "consecutive_failures": b.consecutive_failures,
            }
            for b in self.backends
        ]

    def total_requests(self) -> int:
        return sum(b.requests for b in self.backends)

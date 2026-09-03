from load_balancer import Backend, LeastConnections, LoadBalancer, WeightedRoundRobin


def test_least_connections_prefers_idle():
    lb = LoadBalancer(strategy="least-connections")
    lb.add_backend("a:1")
    lb.add_backend("b:1")
    b = lb.choose()
    assert b is not None
    lb.request_started(b)
    b2 = lb.choose()
    assert b2 is not None and b2.address != b.address


def test_unhealthy_backend_not_selected():
    lb = LoadBalancer(strategy="round-robin", failure_threshold=2, cooldown_seconds=60)
    lb.add_backend("a")
    lb.add_backend("b")
    a = next(x for x in lb.backends if x.address == "a")
    lb.request_finished(a, failed=True)
    lb.request_finished(a, failed=True)  # crosses threshold
    for _ in range(10):
        chosen = lb.choose()
        assert chosen is not None and chosen.address == "b"


def test_health_recovery_after_cooldown():
    fake = {"t": 0.0}
    lb = LoadBalancer(
        strategy="round-robin",
        failure_threshold=1,
        cooldown_seconds=10,
        clock=lambda: fake["t"],
    )
    lb.add_backend("a")
    a = lb.backends[0]
    lb.request_finished(a, failed=True)
    assert a.healthy is False
    fake["t"] = 11.0
    assert a.is_healthy(11.0) is True


def test_weighted_round_robin_repeats_heavy():
    wrr = WeightedRoundRobin()
    a, b = Backend(address="a", weight=3), Backend(address="b", weight=1)
    from collections import Counter

    picks = Counter()
    for _ in range(4):
        p = wrr.pick([a, b])
        picks[p.address] += 1
    assert picks["a"] == 3 and picks["b"] == 1

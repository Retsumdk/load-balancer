# load-balancer

> Weighted HTTP load balancer with round-robin and least-connections strategies, health tracking, and automatic ejection of unhealthy backends.

### What it is

Weighted HTTP load balancer with round-robin and least-connections strategies.

Real, working Python for the Retsumdk ecosystem with an executable test suite.

## Getting started

```bash
pip install -r requirements.txt
pytest -q
```

## License

[MIT](LICENSE) © Retsumdk

## Usage

```python
from load_balancer import LoadBalancer

lb = LoadBalancer(strategy="least-connections", failure_threshold=3, cooldown_seconds=30)
lb.add_backend("10.0.0.1:8080", weight=2)
lb.add_backend("10.0.0.2:8080")

backend = lb.choose()              # None when every backend is ejected
lb.request_started(backend)
try:
    ...
    lb.request_finished(backend)
except Exception:
    lb.request_finished(backend, failed=True)
```

## API

- `add_backend(address, weight=1)`, `remove_backend(address)`, `set_weight(address, weight)`, `set_all_weights(weights)`
- `choose()` — next healthy backend under the configured strategy: `strategy="least-connections"` (the default) picks the fewest active connections, ties broken by total requests; any other value selects nginx-style smooth weighted round-robin by `weight`
- `request_started(backend)` / `request_finished(backend, failed=False)` — connection accounting and failure recording
- `stats()` — per-backend weight, active, requests, healthy, consecutive failures; `total_requests()`

## Behaviour worth knowing

A backend is ejected after `failure_threshold` consecutive failures and re-admitted automatically once `cooldown_seconds` has passed, without an operator touching it. Pass `clock=` to inject time and test the cooldown without sleeping.

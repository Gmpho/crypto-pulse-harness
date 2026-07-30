# Redis Event Stream & Queue Architecture

CryptoPulse uses Redis for real-time task queuing, event streaming, and pub/sub messaging.

## Services

| Service | Container | Port | Purpose |
|---|---|---|---|
| **Redis** | `crypto-pulse-redis` | 6379 (internal) | Primary key-value store, streams, queues |
| **Redis Insight** | `crypto-pulse-redis-insight` | 5540 | GUI browser, workbench, pub/sub monitor |

> **Port 6379 is NOT exposed to the host.** Redis is only reachable from other containers on the `backend-net` bridge. This prevents crypto-miner botnet exploitation (P2Pod, Muhstik, etc. scan for open Redis).

## Key Structure

```
task_queue:critical      → List   — emergency halt / circuit breaker tasks
task_queue:trading       → List   — arbitrage execution, rebalance
task_queue:routine       → List   — market sync, report gen, cleanup
task_queue:completed     → Hash   — acknowledged task IDs
stream:trade_events      → Stream — ordered event log (trade, regime, shield, signal, whale)
```

## Event Types (stream:trade_events)

| Event | Data | Trigger |
|---|---|---|
| `trade_executed` | symbol, side, qty, price | Live trade fill |
| `regime_update` | regime, confidence | Regime engine cycle |
| `shield_trigger` | stance, reason | Bear market circuit breaker |
| `signal_generated` | strategy, direction, score | Signal engine |
| `whale_alert` | token, value_usd, direction | Whale transfer detected |

## Queue Priority Order

Worker drains in strict order: **CRITICAL → TRADING → ROUTINE**

- Critical tasks never wait behind routine maintenance
- Bear Market Shield halts are always processed immediately

## Redis Insight Connection

In the browser at `http://localhost:5540/`:

- **Connection URL**: `redis://default:${REDIS_PASSWORD}@redis:6379`
- Use container name `redis`, not `127.0.0.1` (Docker networking)
- The `REDIS_PASSWORD` value is in your `.env` file

## Security

Redis is secured at two layers:

| Layer | Mechanism |
|---|---|
| **Network** | Port 6379 not exposed to host; only reachable from `backend-net` |
| **Authentication** | `requirepass` with a strong random password (`openssl rand -base64 32`) |
| **Command hardening** | `CONFIG`, `DEBUG`, `SHUTDOWN`, `SAVE`, `BGSAVE`, `BGREWRITEAOF`, `SLAVEOF`, `REPLICAOF` are all disabled via `rename-command` |
| **Memory limit** | `maxmemory 512mb` with `allkeys-lru` eviction prevents OOM |
| **Client limit** | `maxclients 1000` prevents resource exhaustion |

## Configuration

The Redis config lives at `redis/redis.conf` and is mounted into the container. The password is injected at runtime via:

```yaml
command: redis-server /usr/local/etc/redis/redis.conf --requirepass ${REDIS_PASSWORD}
```

## Data Persistence

Redis data is persisted to a Docker named volume (`redis_data`) mapped to `/data` inside the container. Data survives `docker compose down` and `docker compose restart`.

To fully wipe and reset:
```bash
docker compose down -v   # -v removes volumes including redis_data
docker compose up -d
python scripts/populate_redis.py
```

## Resetting Demo Data

```bash
python scripts/populate_redis.py
```

This reads `REDIS_HOST`, `REDIS_PORT`, and `REDIS_PASSWORD` from your environment (or `.env`).

## Production Usage

After confirming the in-memory `InMemoryTaskQueue` works correctly, swap to `RedisTaskQueue`:

```python
from crypto_pulse.devops.redis_queue import RedisTaskQueue
queue = RedisTaskQueue()  # reads REDIS_HOST/PORT/PASSWORD from env
```

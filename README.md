# mini-redis

[![CI](https://github.com/BunKoTuT/mini-redis/actions/workflows/ci.yml/badge.svg)](https://github.com/BunKoTuT/mini-redis/actions/workflows/ci.yml)

A simplified, in-memory Redis server built from scratch in Python using `asyncio`.  
Supports the real **RESP (REdis Serialization Protocol)** as well as inline commands, so it works with both `redis-cli` and `nc`.

## Features
- **Async TCP server** handling multiple concurrent clients (`asyncio`)
- **RESP protocol** parser & encoder (compatible with `redis-cli` and `nc`)
- **Data types:** Strings, integer counters, and Lists (with `WRONGTYPE` checks)
- **Key expiration:** Lazy expiry on access + active expiry via background random sampling (100ms interval), mirroring real Redis
- **Persistence:** Append-Only File (AOF) logging with absolute timestamps (`PEXPIREAT`) and startup replay
- **Zero external dependencies** — Python standard library only

## Supported Commands

| Command | Description |
|---|---|
| `PING` | Returns `+PONG` |
| `SET key value [EX sec \| PX ms]` | Store a string with optional expiry |
| `GET key` | Retrieve a string value |
| `DEL key [key ...]` | Delete one or more keys |
| `EXISTS key [key ...]` | Count existing keys |
| `EXPIRE key seconds` | Set key expiration in seconds |
| `PEXPIREAT key timestamp_ms` | Set absolute expiration timestamp (ms) |
| `TTL key` | Remaining time to live (`-1` no expiry, `-2` missing) |
| `INCR key` | Atomically increment an integer value |
| `LPUSH key val [val ...]` | Prepend values to a list |
| `RPUSH key val [val ...]` | Append values to a list |
| `LRANGE key start stop` | Return a slice of a list (supports negative indices) |

## Quick Start

Start the server:
```bash
python3 server.py
```

Connect with `nc` (or `redis-cli -p 6380`):
```bash
nc localhost 6380
```

Example session:
```text
SET name sakura EX 60
+OK
GET name
$6
sakura
RPUSH tasks study code sleep
:3
LRANGE tasks 0 -1
*3
$5
study
$4
code
$5
sleep
```

## Run Tests
```bash
python3 -m unittest -v
```

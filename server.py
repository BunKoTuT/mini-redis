import asyncio
import time
import random

store = {}  # our in-memory database
expires = {}
WRONGTYPE = b"-WRONGTYPE Operation against a key holding the wrong kind of value\r\n"

async def read_command(reader):
    line = await reader.readline()
    if not line:
        return None
    if not line.startswith(b"*"):            # inline command (from nc)
        return line.decode().split()
    n = int(line[1:])                         # RESP array (from redis-cli)
    args = []
    for _ in range(n):
        length = int((await reader.readline())[1:])
        data = await reader.readexactly(length + 2)
        args.append(data[:-2].decode())
    return args

def bulk(s):
    if s is None:
        return b"$-1\r\n"
    return f"${len(s.encode())}\r\n{s}\r\n".encode()

def now_ms():
    return int(time.time() * 1000)

def integer(n):
    return f":{n}\r\n".encode()

def error(s):
    return f"-ERR {s}\r\n".encode()

def array(items):
    return f"*{len(items)}\r\n".encode() + b"".join(bulk(i) for i in items)

async def active_expire():
    while True:
        await asyncio.sleep(0.1)
        if (expires):
            for key in random.sample(list(expires), min(20, len(expires))):
                check_expired(key)


def execute(args):
    cmd = args[0].upper()
    if cmd == "PING":
        return b"+PONG\r\n"
    if cmd == "SET" and len(args) >= 3:
        key = args[1]
        store[key] = args[2]
        if len(args) >= 5 and args[3].upper() == "PX":
            expires[key] = now_ms() + int(args[4])
        elif len(args) >= 5 and args[3].upper() == "EX":
            expires[key] = now_ms() + int(args[4]) * 1000
        else:
            expires.pop(key, None)
        return b"+OK\r\n"
    if cmd == "GET" and len(args) == 2:
        check_expired(args[1])
        value = store.get(args[1])
        if isinstance(value, list):
            return WRONGTYPE
        return bulk(value)
    if cmd == "DEL" and len(args) >= 2:
        count = 0
        for k in args[1:]:
            check_expired(k)
            expires.pop(k, None)
            if store.pop(k, None) is not None:
                count += 1
        return integer(count)
    if cmd in ("LPUSH", "RPUSH") and len(args) >= 3:
        key = args[1]
        check_expired(key)
        lst = store.setdefault(key, [])
        if not isinstance(lst, list):
            return WRONGTYPE
        for value in args[2:]:
            if cmd == "LPUSH":
                lst.insert(0, value)
            else:
                lst.append(value)
        return integer(len(lst))
    if cmd == "LRANGE" and len(args) == 4:
        key = args[1]
        check_expired(key)
        lst = store.get(key, [])
        if not isinstance(lst, list):
            return WRONGTYPE
        try:
            start, stop = int(args[2]), int(args[3])
        except ValueError:
            return error("value is not an integer or out of range")
        if start < 0:
            start += len(lst)
        if stop < 0:
            stop += len(lst)
        if stop < 0:
            return array([])
        return array(lst[max(start, 0) : stop + 1])
    if cmd == "EXPIRE" and len(args) == 3:
        key = args[1]
        check_expired(key)
        if key not in store:
            return integer(0)
        expires[key] = now_ms() + int(args[2]) * 1000
        return integer(1)
    if cmd == "TTL" and len(args) == 2:
        key = args[1]
        check_expired(key)
        if key not in store:
            return integer(-2)
        if key not in expires:
            return integer(-1)
        return integer((expires[key] - now_ms() + 500) // 1000)
    if cmd == "EXISTS" and len(args) >= 2:
        count = 0
        for key in args[1:]:
            check_expired(key)
            if key in store:
                count += 1
        return integer(count)
    if cmd == "INCR" and len(args) == 2:
        key = args[1]
        check_expired(key)
        value = store.get(key, "0")
        if isinstance(value, list):
            return b"-WRONGTYPE Operation against a key holding the wrong kind of value\r\n"
        try:
            number = int(value) + 1
        except ValueError:
            return error("value is not an integer or out of range")
        store[key] = str(number)
        return integer(number)
    
    return f"-ERR unknown command '{args[0]}'\r\n".encode()

def check_expired(key):
    if key in expires and now_ms() >= expires[key]:
        store.pop(key, None)
        expires.pop(key, None)
        print("expired:", key)

async def handle_client(reader, writer):
    try:
        while (args := await read_command(reader)) is not None:
            if args:
                writer.write(execute(args))
                await writer.drain()
    except (ConnectionResetError, asyncio.IncompleteReadError):
        pass
    finally:
        writer.close()

async def main():
    asyncio.create_task(active_expire())
    server = await asyncio.start_server(handle_client, "127.0.0.1", 6380)
    print("Listening on 6380")
    async with server:
        await server.serve_forever()

asyncio.run(main())

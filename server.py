import asyncio
import time

store = {}  # our in-memory database
expires = {}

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

def execute(args):
    cmd = args[0].upper()
    key = args[1]
    if cmd == "PING":
        return b"+PONG\r\n"
    if cmd == "SET" and len(args) >= 3:
        store[args[1]] = args[2]
        if args[3].upper() == "PX" and len(args) >= 5:
            expires[key] = now_ms() + int(args[4])
        else:
            expires.pop(key, None)
        return b"+OK\r\n"
    if cmd == "GET" and len(args) == 2:
        check_expired(args[1])
        return bulk(store.get(args[1]))
    if cmd == "DEL" and len(args) >= 2:
        count = sum(1 for k in args[1:] if store.pop(k, None) is not None)
        return f":{count}\r\n".encode()
    if cmd == "EXPIRE" and len(args) >= 2:
        return
    return f"-ERR unknown command '{args[0]}'\r\n".encode()

def check_expired(key):
    # TODO: if key is in expires and the time has passed,
    #       delete it from both store and expires
    if key in expires and now_ms() >= expires[key]:
        store.pop(key, None)
        expires.pop(key, None)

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
    server = await asyncio.start_server(handle_client, "127.0.0.1", 6380)
    print("Listening on 6380")
    async with server:
        await server.serve_forever()

asyncio.run(main())

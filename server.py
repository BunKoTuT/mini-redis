import asyncio

store = {}  # our in-memory database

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

def execute(args):
    cmd = args[0].upper()
    if cmd == "PING":
        return b"+PONG\r\n"
    if cmd == "SET" and len(args) >= 3:
        store[args[1]] = args[2]
        return b"+OK\r\n"
    if cmd == "GET" and len(args) == 2:
        return bulk(store.get(args[1]))
    if cmd == "DEL" and len(args) >= 2:
        count = sum(1 for k in args[1:] if store.pop(k, None) is not None)
        return f":{count}\r\n".encode()
    return f"-ERR unknown command '{args[0]}'\r\n".encode()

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

import asyncio

async def handle_client(reader, writer):
    while True:
        data = await reader.read(1024)
        if not data:
            break
        writer.write(b"+PONG\r\n")
        await writer.drain()
    writer.close()

async def main():
    server = await asyncio.start_server(handle_client, "127.0.0.1", 6380)
    print("Listening on 6380")
    async with server:
        await server.serve_forever()

asyncio.run(main())

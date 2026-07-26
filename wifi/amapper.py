#!/usr/bin/env python3 

import asyncio

# artificially limit connections to avoid errors and crashing
async def scan_port(semaphore, host, port):
    async with semaphore:
        try:
            #attempt to conn
            conn = asyncio.open_connection(host,port)
            _, writer = await asyncio.wait_for(conn, timeout=1.0)
            print(f"[+] Port {port} is OPEN")
            writer.close()
            await writer.wait_closed()
            return port
        except:
            return None

async def main():
  """ Asynchronous Python Nmapper Tool """
    host = "127.0.0.1"
    # limit 1,000 concurrent connections
    sema = asyncio.Semaphore(1000)
    tasks = [scan_port(sema, host, port) for port in range(1, 1025)]
    await asyncio.gather(*tasks)

if __name__ == '__main__':
  print("--- Asynchronous Python Nmapper Tool ---")
    asyncio.run(main())

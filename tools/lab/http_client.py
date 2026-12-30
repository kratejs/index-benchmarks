"""An isolated, loopback-only client. No process sampling or Playwright in this interpreter."""

import asyncio
import hashlib
import json
import re
import sys
import time

HOST = "127.0.0.1"


def personalized(body, user):
    cleaned = re.sub(rb"<!--.*?-->", b"", body, flags=re.S)
    return (
        re.search(rb'<span [^>]*\bid="?user"?[^>]*>\s*' + str(user).encode() + rb"\s*</span>", cleaned)
        is not None
    )


def decoded(header, body, *, chunks=None):
    if not header.startswith(b"HTTP/1.1 200 "):
        raise ValueError("invalid HTTP status")
    if b"transfer-encoding: chunked" in header.lower():
        if chunks is None:
            chunks = []
        while body:
            line, body = body.split(b"\r\n", 1)
            n = int(line.split(b";")[0], 16)
            if n == 0 and body.endswith(b"\r\n"):
                return b"".join(chunks)
            if n <= 0 or body[n : n + 2] != b"\r\n":
                raise ValueError("incomplete HTTP chunk")
            chunks.append(body[:n])
            body = body[n + 2 :]
        raise ValueError("no final HTTP chunk")
    length = re.search(rb"\r\ncontent-length:\s*([0-9]+)\r\n", header, re.I)
    if length and int(length[1]) != len(body):
        raise ValueError("incomplete HTTP body")
    return body


async def run(port, count):
    if not (0 < port < 65536 and 1 <= count <= 1000):
        raise ValueError("invalid local fixture")
    streams = []

    async def connect(user):
        reader, writer = await asyncio.open_connection(HOST, port)
        request = f"GET /?user={user} HTTP/1.1\r\nHost: {HOST}:{port}\r\nConnection: close\r\n\r\n".encode()
        streams.append((reader, writer, request, user))

    try:
        # Preconnect in small batches so a kernel SYN backlog cannot masquerade
        # as framework throughput. All clients must be waiting before timing.
        for start_index in range(0, count, 64):
            await asyncio.gather(*(connect(i + 1) for i in range(start_index, min(start_index + 64, count))))
        if len(streams) != count or any(reader.at_eof() for reader, _, _, _ in streams):
            raise ValueError("server closed a connection before the barrier")
        print("ready", flush=True)
        if sys.stdin.readline().strip() != "send":
            raise ValueError("missing barrier")
        start = time.perf_counter()
        pending = []
        for reader, writer, request, user in streams:
            writer.write(request)
            pending.append((reader, writer, user, (time.perf_counter() - start) * 1000))

        async def response(reader, writer, user, issued):
            await writer.drain()
            first = await reader.readexactly(1)
            stamp = time.perf_counter()
            header = first + await reader.readuntil(b"\r\n\r\n")
            body = await reader.read()
            stop = time.perf_counter()
            return user, issued, (stamp - start) * 1000, (stop - start) * 1000, header, body

        results = await asyncio.gather(*(response(*args) for args in pending))
        # Parse and check only after timing all responses. A slow validator
        # must never add work to another user's measured response time.
        data = {
            "verified_users": [],
            "issued_ms": [],
            "first_ms": [],
            "complete_ms": [],
            "body_bytes": [],
            "body_sha256": [],
            "http_chunks": [],
        }
        for user, issued, first, end, header, payload in sorted(results):
            chunks = []
            body = decoded(header, payload, chunks=chunks)
            if not personalized(body, user) or b'id="result"' not in body:
                raise ValueError("wrong personalized response")
            data["verified_users"].append(user)
            data["body_bytes"].append(len(body))
            data["body_sha256"].append(hashlib.sha256(body).hexdigest())
            data["http_chunks"].append(len(chunks))
            data["issued_ms"].append(issued)
            data["first_ms"].append(first)
            data["complete_ms"].append(end)
        print(json.dumps(data, allow_nan=False))
    finally:
        for _, writer, _, _ in streams:
            writer.close()


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(run(int(sys.argv[1]), int(sys.argv[2])), timeout=90))

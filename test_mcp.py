"""Manual test script for xhs_mcp_server STDIO protocol."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time


def main() -> int:
    cmd = [
        r"C:\Users\Mi\AppData\Local\Programs\Python\Python312\python.exe",
        "-m",
        "xhs_mcp_server",
    ]
    env = os.environ.copy()
    env.setdefault("phone", "15251712656")
    env.setdefault("json_path", r"C:\Users\Mi\xiaohongshu_cookies.json")

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )

    def send(message: dict) -> None:
        assert proc.stdin is not None
        body = json.dumps(message, ensure_ascii=False).encode("utf-8")
        proc.stdin.write(body + b"\n")
        proc.stdin.flush()

    def read(timeout: float = 10.0) -> dict | None:
        assert proc.stdout is not None
        end = time.time() + timeout
        while time.time() < end:
            line = proc.stdout.readline()
            if not line:
                continue
            strip = line.strip()
            if not strip:
                continue
            if strip.startswith(b"{"):
                try:
                    return json.loads(strip)
                except json.JSONDecodeError:
                    print("STDOUT:", strip.decode("utf-8", "ignore"))
                    continue
            lower = strip.lower()
            if lower.startswith(b"content-length:"):
                try:
                    length = int(strip.split(b":", 1)[1].strip())
                except ValueError:
                    print("STDOUT:", strip.decode("utf-8", "ignore"))
                    continue
                while True:
                    header_line = proc.stdout.readline()
                    if not header_line or header_line in (b"\r\n", b"\n"):
                        break
                body = proc.stdout.read(length)
                if not body:
                    continue
                try:
                    return json.loads(body.decode("utf-8"))
                except json.JSONDecodeError:
                    print("STDOUT:", body.decode("utf-8", "ignore"))
                    continue
            else:
                print("STDOUT:", strip.decode("utf-8", "ignore"))
        return None

    send(
        {
            "jsonrpc": "2.0",
            "id": 0,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "debug", "version": "0.1"},
            },
        }
    )
    print("Waiting for initialize response...")
    resp = read()
    print("Response:", resp)

    send({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
    send({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "create_note",
            "arguments": {
                "title": "测试",
                "content": "这是一条测试笔记",
                "images": [],
            },
        },
    })
    print("Waiting for create_note response...")
    resp = read()
    print("Response:", resp)

    proc.terminate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

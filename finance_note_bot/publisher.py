"""Xiaohongshu MCP publishers (HTTP + stdio)."""

from __future__ import annotations

import json
import logging
import os
import subprocess
from typing import Iterable, Sequence
import time

import requests

from .config import MCPConfig


LOGGER = logging.getLogger(__name__)


class PublisherProtocol:
    def publish(self, title: str, content: str, topics: Sequence[str], images: Iterable[str] | None = None) -> dict:
        raise NotImplementedError


def create_publisher(config: MCPConfig | None) -> PublisherProtocol | None:
    if config is None:
        return None
    if config.transport == "stdio":
        if not config.command:
            raise ValueError("XHS MCP stdio command not configured")
        return XiaohongshuStdIOPublisher(
            command=config.command,
            args=config.args,
            extra_env=config.extra_env,
            timeout=config.timeout_seconds,
            tool_name=config.tool_name,
        )
    if not (config.endpoint and config.token):
        raise ValueError("XHS MCP HTTP endpoint/token not configured")
    return XiaohongshuHTTPPublisher(
        endpoint=config.endpoint,
        token=config.token,
        timeout=config.timeout_seconds,
    )


class XiaohongshuHTTPPublisher(PublisherProtocol):
    def __init__(self, endpoint: str, token: str, timeout: int = 30):
        self.endpoint = endpoint.rstrip("/")
        self.token = token
        self.timeout = timeout

    def publish(self, title: str, content: str, topics: Sequence[str], images: Iterable[str] | None = None) -> dict:
        if not title or not content:
            raise ValueError("title and content are required")
        payload = _build_payload(title, content, topics, images)
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        }
        LOGGER.info("Publishing note to XHS MCP %s", self.endpoint)
        resp = requests.post(f"{self.endpoint}/publish_note", headers=headers, json=payload, timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()
        LOGGER.info("Published note id=%s", data.get("note_id"))
        return data


class XiaohongshuStdIOPublisher(PublisherProtocol):
    def __init__(
        self,
        command: str,
        args: Sequence[str],
        extra_env: dict[str, str],
        timeout: int = 30,
        tool_name: str = "publish_note",
    ):
        self.command = command
        self.args = list(args)
        self.extra_env = dict(extra_env)
        self.timeout = timeout
        self.tool_name = tool_name

    def publish(self, title: str, content: str, topics: Sequence[str], images: Iterable[str] | None = None) -> dict:
        if not title or not content:
            raise ValueError("title and content are required")
        payload = _build_payload(title, content, topics, images)
        tool_arguments = {
            "title": payload["title"],
            "content": payload["content"],
            "images": payload["images"],
        }
        initialize = {
            "jsonrpc": "2.0",
            "id": 0,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "finance-note-bot", "version": "0.1.0"},
            },
        }
        client_initialized = {
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
            "params": {},
        }
        note_request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": self.tool_name,
                "arguments": tool_arguments,
            },
        }
        env = os.environ.copy()
        env.update(self.extra_env)
        command_list = [self.command, *self.args]
        LOGGER.info("Publishing note via XHS MCP stdio command: %s", command_list)
        try:
            proc = subprocess.Popen(
                command_list,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
            )
        except FileNotFoundError as exc:
            raise RuntimeError(f"Failed to start MCP stdio command: {exc}") from exc

        try:
            _send_mcp_message(proc, initialize)
            self._await_response(proc, target_id=0)
            _send_mcp_message(proc, client_initialized)
            _send_mcp_message(proc, note_request)
            publish_response = self._await_response(proc, target_id=1)
        finally:
            try:
                proc.terminate()
                _, stderr_data = proc.communicate(timeout=1)
            except subprocess.TimeoutExpired:
                proc.kill()
                _, stderr_data = proc.communicate()
            if stderr_data:
                LOGGER.warning("XHS MCP stdio stderr: %s", stderr_data.decode(errors="ignore"))

        if not publish_response:
            raise RuntimeError("No publish_note response from MCP stdio agent")
        if "error" in publish_response:
            raise RuntimeError(f"MCP publish failed: {publish_response['error']}")
        result = publish_response.get("result", {})
        if result.get("isError"):
            raise RuntimeError(f"MCP publish reported error: {result}")
        message = _extract_text_content(result)
        output = {"note_id": message or "", "raw": result}
        LOGGER.info("Published note response=%s", message or result)
        return output

    def _await_response(self, proc: subprocess.Popen, target_id: int) -> dict | None:
        deadline = time.time() + self.timeout
        while time.time() < deadline:
            msg = _read_single_message(proc.stdout, deadline - time.time())
            if msg is None:
                continue
            if msg.get("id") == target_id:
                return msg
            if msg.get("method") == "notifications/log":
                LOGGER.log(_log_level(msg), msg.get("params", {}).get("message"))
        raise TimeoutError("Timed out waiting for MCP response")


def _build_payload(title: str, content: str, topics: Sequence[str], images: Iterable[str] | None) -> dict:
    return {
        "title": title,
        "content": content,
        "topics": list(topics),
        "images": list(images or []),
    }


def _send_mcp_message(proc: subprocess.Popen, message: dict) -> None:
    if proc.stdin is None:
        raise RuntimeError("MCP stdio process has no stdin")
    body = json.dumps(message, ensure_ascii=False).encode("utf-8")
    proc.stdin.write(body + b"\n")
    proc.stdin.flush()


def _read_single_message(stream, timeout: float) -> dict | None:
    if stream is None:
        return None
    deadline = time.time() + timeout
    while time.time() < deadline:
        line = stream.readline()
        if not line:
            continue
        stripped = line.strip()
        if not stripped:
            continue
        # Fallback for agents that already emit raw JSON per line.
        if stripped.startswith(b"{"):
            try:
                return json.loads(stripped)
            except json.JSONDecodeError:
                LOGGER.debug("Ignoring malformed MCP JSON: %s", stripped)
                continue
        header_lower = stripped.lower()
        if header_lower.startswith(b"content-length:"):
            try:
                content_length = int(stripped.split(b":", 1)[1].strip())
            except ValueError:
                LOGGER.debug("Invalid Content-Length header: %s", stripped)
                continue
            # Consume the remaining headers until a blank line.
            while True:
                header_line = stream.readline()
                if not header_line or header_line in (b"\r\n", b"\n"):
                    break
            body = _read_exact(stream, content_length)
            if body is None:
                continue
            try:
                return json.loads(body.decode("utf-8"))
            except json.JSONDecodeError:
                LOGGER.debug("Failed to decode MCP body: %s", body)
                continue
        else:
            LOGGER.debug("Ignoring MCP stdout: %s", stripped.decode(errors="ignore"))
    return None


def _read_exact(stream, size: int) -> bytes | None:
    if stream is None:
        return None
    chunks: list[bytes] = []
    remaining = size
    while remaining > 0:
        chunk = stream.read(remaining)
        if not chunk:
            return None
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _extract_text_content(result: dict) -> str:
    content = result.get("content") or []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            return block.get("text", "")
    return ""


def _log_level(message: dict) -> int:
    params = message.get("params", {})
    level = params.get("level", "info").upper()
    return getattr(logging, level, logging.INFO)

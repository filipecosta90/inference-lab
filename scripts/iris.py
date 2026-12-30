"""Minimal stateless Iris MCP client. HTTPS only; credentials come from environment."""

import argparse
import json
import os
from pathlib import Path
import re
import urllib.error
import urllib.parse
import urllib.request

from scripts.validate_manifest import SHA, SHA256, nonempty


class IrisError(RuntimeError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise IrisError("Iris redirect refused")


def config(environ):
    names = ("IRIS_AGENT_MEMORY_URL", "IRIS_AGENT_MEMORY_STORE_ID", "IRIS_AGENT_MEMORY_API_KEY",
             "IRIS_OWNER_ID", "IRIS_NAMESPACE_ID", "IRIS_AGENT_ID")
    if any(not nonempty(environ.get(name)) for name in names):
        raise IrisError("Missing Iris configuration; see .env.example")
    base = environ[names[0]].rstrip("/")
    parsed = urllib.parse.urlsplit(base)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment or parsed.path not in ("", "/")):
        raise IrisError("Iris base URL must be a bare HTTPS origin without credentials")
    store = environ[names[1]]
    if not re.fullmatch(r"[A-Za-z0-9_-]+", store):
        raise IrisError("Invalid Iris store ID")
    return {
        "url": f"{base}/iris/data/v1/agent-memory/stores/{store}/mcp",
        "key": environ[names[2]], "owner": environ[names[3]],
        "namespace": environ[names[4]], "agent": environ[names[5]],
    }


def evidence(record):
    if not isinstance(record, dict):
        raise IrisError("Evidence must be an object")
    for field in ("id", "text", "experiment_id", "git_url"):
        if not nonempty(record.get(field)):
            raise IrisError(f"Evidence requires {field}")
    commit = record.get("git_commit")
    if not isinstance(commit, str) or not SHA.fullmatch(commit):
        raise IrisError("Evidence requires full git_commit")
    parsed = urllib.parse.urlsplit(record["git_url"])
    if (parsed.scheme != "https" or parsed.hostname != "github.com" or parsed.query
            or parsed.fragment or parsed.username or parsed.password
            or not re.fullmatch(r"/[^/]+/[^/]+/commit/" + commit, parsed.path)):
        raise IrisError("Evidence git_url must identify the exact immutable GitHub commit")
    artifacts = record.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise IrisError("Evidence requires checksummed artifacts")
    for item in artifacts:
        if (not isinstance(item, dict) or not nonempty(item.get("uri"))
                or not isinstance(item.get("sha256"), str) or not SHA256.fullmatch(item["sha256"])):
            raise IrisError("Invalid artifact evidence")
    return record


class Client:
    def __init__(self, settings, transport=None):
        self.settings = settings
        self.protocol = "2025-11-25"
        self.sequence = 0
        self.transport = transport or self.http
        self.tool_names = set()

    def http(self, message):
        request = urllib.request.Request(self.settings["url"], data=json.dumps(message).encode(), headers={
            "Authorization": "Bearer " + self.settings["key"],
            "Content-Type": "application/json", "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": self.protocol,
        })
        try:
            with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as reply:
                body = reply.read(4 * 1024 * 1024 + 1)
                if len(body) > 4 * 1024 * 1024:
                    raise IrisError("Iris response exceeds limit")
                if "id" not in message:
                    return None
                return json.loads(body)
        except urllib.error.HTTPError as exc:
            raise IrisError(f"Iris HTTP error {exc.code}; response body omitted") from None
        except (urllib.error.URLError, TimeoutError, ValueError, OSError):
            raise IrisError("Iris transport or JSON error; details omitted") from None

    def rpc(self, method, params):
        self.sequence += 1
        reply = self.transport({"jsonrpc": "2.0", "id": self.sequence, "method": method, "params": params})
        if (not isinstance(reply, dict) or reply.get("jsonrpc") != "2.0"
                or reply.get("id") != self.sequence or "error" in reply or "result" not in reply):
            raise IrisError("Invalid or failed MCP response; details omitted")
        return reply["result"]

    def initialize(self):
        result = self.rpc("initialize", {"protocolVersion": self.protocol, "capabilities": {},
                                         "clientInfo": {"name": "inference-lab", "version": "0.1.0"}})
        if not isinstance(result, dict) or result.get("protocolVersion") not in (
                "2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"):
            raise IrisError("Unsupported negotiated MCP version")
        self.protocol = result["protocolVersion"]
        self.transport({"jsonrpc": "2.0", "method": "notifications/initialized"})
        all_tools = []
        params = {}
        cursors = set()
        while True:
            result = self.rpc("tools/list", params)
            if not isinstance(result, dict) or not isinstance(result.get("tools"), list):
                raise IrisError("Invalid tool discovery response")
            all_tools.extend(result["tools"])
            cursor = result.get("nextCursor")
            if cursor is None:
                break
            if not isinstance(cursor, str) or cursor in cursors or len(cursors) >= 100:
                raise IrisError("Invalid tool pagination")
            cursors.add(cursor)
            params = {"cursor": cursor}
        if any(not isinstance(tool, dict) or not nonempty(tool.get("name")) for tool in all_tools):
            raise IrisError("Invalid tool discovery response")
        self.tool_names = {tool["name"] for tool in all_tools}
        return all_tools

    def call(self, name, arguments):
        if name not in self.tool_names:
            raise IrisError("Required tool not discovered; inspect live tools/list schema")
        result = self.rpc("tools/call", {"name": name, "arguments": arguments})
        if not isinstance(result, dict) or result.get("isError"):
            raise IrisError("Iris tool failed; details omitted")
        payload = result.get("structuredContent")
        if payload is None:
            try:
                payload = json.loads(next(x["text"] for x in result["content"] if x.get("type") == "text"))
            except (KeyError, StopIteration, ValueError, TypeError, AttributeError):
                raise IrisError("Invalid Iris tool payload") from None
        if not isinstance(payload, dict) or payload.get("errors") or payload.get("error"):
            raise IrisError("Iris operation returned invalid data or partial errors; inspect service privately")
        return payload

    def search(self, query):
        return self.call("search_long_term_memory", {
            "text": query, "owner_id": self.settings["owner"],
            "namespace_id": self.settings["namespace"], "limit": 10,
        })

    def record(self, record):
        record = evidence(record)
        return self.call("create_long_term_memories", {"idempotency_key": record["id"], "memories": [{
            "id": record["id"], "text": record["text"], "owner_id": self.settings["owner"],
            "namespace_id": self.settings["namespace"], "topics": [record["experiment_id"]],
            "attributes": {"author": self.settings["agent"], "git_commit": record["git_commit"],
                           "git_url": record["git_url"], "artifacts": record["artifacts"]},
        }]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("tools")
    sub.add_parser("search").add_argument("query")
    sub.add_parser("record").add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        record = evidence(json.loads(args.path.read_text())) if args.command == "record" else None
        client = Client(config(os.environ))
        result = client.initialize()
        if args.command == "search":
            result = client.search(args.query)
        elif args.command == "record":
            result = client.record(record)
        print(json.dumps(result, indent=2))
    except (IrisError, OSError, ValueError):
        parser.exit(1, "Iris request failed; check configuration, TLS, scopes and live schema privately. No search result is implied.\n")


if __name__ == "__main__":
    main()

import json
import unittest
from unittest.mock import patch
import urllib.error

from scripts.iris import Client, IrisError, NoRedirect, config, evidence


ENV = {
    "IRIS_AGENT_MEMORY_URL": "https://memory.example.invalid",
    "IRIS_AGENT_MEMORY_STORE_ID": "test-store",
    "IRIS_AGENT_MEMORY_API_KEY": "dummy-test-value",
    "IRIS_OWNER_ID": "inference-lab",
    "IRIS_NAMESPACE_ID": "experiments",
    "IRIS_AGENT_ID": "codex",
}


def record():
    return dict(id="HOP-001-fixture", text="Synthetic test evidence", experiment_id="HOP-001",
                git_commit="a" * 40, git_url="https://github.com/example/lab/commit/" + "a" * 40,
                artifacts=[dict(uri="https://example.invalid/raw.json", sha256="b" * 64)])


class Transport:
    def __init__(self):
        self.messages = []
        self.payload = {"structuredContent": {"memories": []}}
        self.version = "2025-11-25"

    def __call__(self, message):
        self.messages.append(message)
        method = message["method"]
        if "id" not in message:
            return None
        if method == "initialize":
            result = {"protocolVersion": self.version}
        elif method == "tools/list":
            result = {"tools": [{"name": "search_long_term_memory"}, {"name": "create_long_term_memories"}]}
        else:
            result = self.payload
        return {"jsonrpc": "2.0", "id": message["id"], "result": result}


class IrisTests(unittest.TestCase):
    def test_missing_configuration_fails_closed(self):
        with self.assertRaises(IrisError):
            config({})

    def test_https_origin_required(self):
        for url in ("http://host", "https://user:pass@host", "https://host/path", "https://host?q=x", "https://host#frag"):
            with self.subTest(url=url), self.assertRaises(IrisError):
                config({**ENV, "IRIS_AGENT_MEMORY_URL": url})

    def test_store_path_injection_rejected(self):
        with self.assertRaises(IrisError):
            config({**ENV, "IRIS_AGENT_MEMORY_STORE_ID": "../other"})

    def test_redirect_refused(self):
        with self.assertRaises(IrisError):
            NoRedirect().redirect_request(None, None, 302, "", {}, "https://elsewhere.invalid")

    def test_handshake_and_shared_scope(self):
        transport = Transport()
        client = Client(config(ENV), transport)
        client.initialize()
        self.assertEqual(client.search("previous HOP-001"), {"memories": []})
        self.assertEqual([x["method"] for x in transport.messages],
                         ["initialize", "notifications/initialized", "tools/list", "tools/call"])
        args = transport.messages[-1]["params"]["arguments"]
        self.assertEqual(args["owner_id"], "inference-lab")
        self.assertEqual(args["namespace_id"], "experiments")
        self.assertNotIn(ENV["IRIS_AGENT_MEMORY_API_KEY"], json.dumps(transport.messages))

    def test_unknown_protocol_rejected(self):
        transport = Transport()
        transport.version = "unknown"
        with self.assertRaises(IrisError):
            Client(config(ENV), transport).initialize()

    def test_mismatched_response_id_rejected(self):
        client = Client(config(ENV), lambda msg: {"jsonrpc": "2.0", "id": 999, "result": {}})
        with self.assertRaises(IrisError):
            client.initialize()

    def test_json_rpc_error_rejected(self):
        client = Client(config(ENV), lambda msg: {"jsonrpc": "2.0", "id": msg["id"], "error": {"message": "private"}})
        with self.assertRaises(IrisError) as error:
            client.initialize()
        self.assertNotIn("private", str(error.exception))

    def test_tool_error_and_partial_failure_are_not_results(self):
        for payload in ({"isError": True, "content": [{"text": "private"}]},
                        {"structuredContent": {"errors": ["duplicate"]}},
                        {"structuredContent": []}, {"content": []}):
            transport = Transport()
            client = Client(config(ENV), transport)
            client.initialize()
            transport.payload = payload
            with self.subTest(payload=payload), self.assertRaises(IrisError):
                client.search("test")

    def test_text_response_supported(self):
        transport = Transport()
        transport.payload = {"content": [{"type": "text", "text": '{"memories": []}'}]}
        client = Client(config(ENV), transport)
        client.initialize()
        self.assertEqual(client.search("test"), {"memories": []})

    def test_undiscovered_tool_not_called(self):
        transport = Transport()
        with self.assertRaises(IrisError):
            Client(config(ENV), transport).search("test")
        self.assertEqual(transport.messages, [])

    def test_record_links_evidence_and_author(self):
        transport = Transport()
        client = Client(config(ENV), transport)
        client.initialize()
        client.record(record())
        args = transport.messages[-1]["params"]["arguments"]
        self.assertRegex(args["idempotency_key"], r"^[0-9a-f-]{36}$")
        self.assertEqual(args["memories"][0]["attributes"]["author"], "codex")
        self.assertEqual(args["memories"][0]["attributes"]["git_commit"], "a" * 40)
        client.record({**record(), "text": "A different create command"})
        self.assertNotEqual(transport.messages[-1]["params"]["arguments"]["idempotency_key"], args["idempotency_key"])

    def test_mutable_or_mismatched_evidence_rejected(self):
        for change in (dict(git_commit="main"), dict(artifacts=[]),
                       dict(git_url="https://github.com/example/lab/commit/" + "c" * 40),
                       dict(git_url="https://github.com/example/lab/tree/main")):
            with self.subTest(change=change), self.assertRaises(IrisError):
                evidence({**record(), **change})

    def test_http_error_omits_response_details(self):
        with patch("urllib.request.build_opener") as factory:
            factory.return_value.open.side_effect = urllib.error.HTTPError(
                "https://example.invalid/private", 403, "secret-message", {}, None)
            with self.assertRaises(IrisError) as error:
                Client(config(ENV)).http({"id": 1})
            self.assertNotIn("secret-message", str(error.exception))
            self.assertNotIn("private", str(error.exception))

    def test_tool_pagination(self):
        transport = Transport()

        def paged(message):
            if message["method"] == "tools/list" and "cursor" not in message["params"]:
                return {"jsonrpc": "2.0", "id": message["id"], "result": {"tools": [], "nextCursor": "next"}}
            return transport(message)

        client = Client(config(ENV), paged)
        self.assertEqual(len(client.initialize()), 2)
        self.assertEqual(transport.messages[-1]["params"], {"cursor": "next"})


if __name__ == "__main__":
    unittest.main()

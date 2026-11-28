import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from uuid import uuid4

from or_discovery.config import Settings
from or_discovery.errors import LLMError
from or_discovery.llm import ChatMessage, MockLLMAdapter, OpenAICompatibleAdapter, create_adapter


class LLMTests(unittest.TestCase):
    def setUp(self):
        self.token = uuid4().hex  # Generated test credential; never a real API key.
        self.settings = Settings(provider="openai-compatible", model="configured-model", api_key=self.token)

    def test_mock_is_deterministic_and_uses_last_user_message(self):
        adapter = create_adapter(Settings())
        messages = [ChatMessage("system", "instruction"), ChatMessage("user", "中文问题"), ChatMessage("assistant", "old reply")]
        with patch("or_discovery.llm.build_opener") as opener:
            first = adapter.complete(messages)
            second = adapter.complete(messages)
        self.assertIsInstance(adapter, MockLLMAdapter)
        self.assertEqual(first, second)
        self.assertEqual(first.content, "[mock] 中文问题")
        self.assertEqual(first.provider, "mock")
        opener.assert_not_called()

    def test_invalid_messages_are_rejected(self):
        for messages in ([], ["bad"]):
            with self.subTest(messages=messages), self.assertRaises(LLMError):
                MockLLMAdapter().complete(messages)
        for role, content in (("tool", "text"), ("user", " ")):
            with self.subTest(role=role, content=content), self.assertRaises(ValueError):
                ChatMessage(role, content)

    def test_factory_selects_real_adapter(self):
        self.assertIsInstance(create_adapter(self.settings), OpenAICompatibleAdapter)

    def test_http_request_and_unified_response(self):
        payload = {"model": "returned-model", "choices": [{"message": {"content": "response text"}}], "usage": {"total_tokens": 12}}
        with patch("or_discovery.llm.build_opener") as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = json.dumps(payload).encode()
            result = OpenAICompatibleAdapter(self.settings).complete([ChatMessage("user", "你好")])
        request = opener.return_value.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.openai.com/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer " + self.token)
        self.assertEqual(request.method, "POST")
        self.assertEqual(json.loads(request.data)["messages"], [{"role": "user", "content": "你好"}])
        self.assertEqual(opener.return_value.open.call_args.kwargs["timeout"], 30)
        self.assertEqual(result.to_dict(), {"content": "response text", "model": "returned-model", "provider": "openai-compatible", "usage": {"total_tokens": 12}})

    def test_http_and_connection_errors_do_not_leak_secrets(self):
        for failure in (HTTPError("https://example.test", 401, self.token, {}, io.BytesIO(self.token.encode())), URLError(self.token), TimeoutError(self.token)):
            with self.subTest(error=type(failure).__name__), patch("or_discovery.llm.build_opener") as opener:
                opener.return_value.open.side_effect = failure
                with self.assertRaises(LLMError) as result:
                    OpenAICompatibleAdapter(self.settings).complete([ChatMessage("user", "hello")])
                self.assertNotIn(self.token, str(result.exception))

    def test_bad_responses_are_rejected(self):
        for payload in (b"not json", b"[]", b'{}', b'{"choices": []}', b'{"choices": [{"message": {"content": null}}]}', b'{"choices": [{"message": {"content": "ok"}}], "usage": [1]}'):
            with self.subTest(payload=payload), patch("or_discovery.llm.build_opener") as opener:
                opener.return_value.open.return_value.__enter__.return_value.read.return_value = payload
                with self.assertRaises(LLMError):
                    OpenAICompatibleAdapter(self.settings).complete([ChatMessage("user", "hello")])

    def test_response_size_limit_is_enforced(self):
        with patch("or_discovery.llm.build_opener") as opener, patch.object(OpenAICompatibleAdapter, "MAX_RESPONSE_BYTES", 10):
            opener.return_value.open.return_value.__enter__.return_value.read.return_value = b"x" * 11
            with self.assertRaisesRegex(LLMError, "size limit"):
                OpenAICompatibleAdapter(self.settings).complete([ChatMessage("user", "hello")])

    def test_redirect_handler_refuses_forwarding_credentials(self):
        with patch("or_discovery.llm.build_opener") as opener:
            opener.return_value.open.return_value.__enter__.return_value.read.return_value = b'{"choices":[{"message":{"content":"ok"}}]}'
            OpenAICompatibleAdapter(self.settings).complete([ChatMessage("user", "hello")])
        handler = opener.call_args.args[0]
        self.assertIsNone(handler.redirect_request(None, None, 302, "Found", {}, "https://other.test"))


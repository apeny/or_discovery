import json
from uuid import uuid4

from or_discovery.config import Settings, read_env_file
from or_discovery.errors import ConfigurationError

from tests.helpers import FileTestCase


class ConfigTests(FileTestCase):
    def test_defaults_are_mock_without_credentials(self):
        settings = Settings.from_env(None, {})
        self.assertEqual((settings.provider, settings.model, settings.api_key), ("mock", "mock-v1", ""))

    def test_dotenv_supports_bom_quotes_and_environment_precedence(self):
        path = self.write("settings.env", '# comment\nexport OR_DISCOVERY_LLM_PROVIDER="mock"\nOR_DISCOVERY_LLM_MODEL=\'文件模型\'\nOR_DISCOVERY_LLM_TIMEOUT_SECONDS=12\n', "utf-8-sig")
        settings = Settings.from_env(path, {"OR_DISCOVERY_LLM_MODEL": "environment-model"})
        self.assertEqual(settings.model, "environment-model")
        self.assertEqual(settings.timeout_seconds, 12)

    def test_missing_dotenv_is_allowed(self):
        self.assertEqual(Settings.from_env(self.root / "absent", {}).provider, "mock")

    def test_dotenv_does_not_execute_or_expand_values(self):
        path = self.write("settings.env", 'VALUE="$(some_command) ${SECRET}"\n')
        self.assertEqual(read_env_file(path)["VALUE"], "$(some_command) ${SECRET}")

    def test_dotenv_errors_hide_assignment_values(self):
        token = uuid4().hex
        for content in (f"{token}\n", f'OR_DISCOVERY_LLM_API_KEY="{token}\n'):
            path = self.write("bad.env", content)
            with self.assertRaises(ConfigurationError) as result:
                read_env_file(path)
            self.assertNotIn(token, str(result.exception))

    def test_invalid_timeout_is_rejected(self):
        for value in ("0", "-1", "nan", "inf", "not-a-number"):
            with self.subTest(value=value), self.assertRaises(ConfigurationError):
                Settings.from_env(None, {"OR_DISCOVERY_LLM_TIMEOUT_SECONDS": value})

    def test_invalid_provider_is_rejected(self):
        with self.assertRaises(ConfigurationError):
            Settings.from_env(None, {"OR_DISCOVERY_LLM_PROVIDER": "unknown"})

    def test_real_provider_requires_explicit_model_and_key(self):
        for changes in ({}, {"OR_DISCOVERY_LLM_MODEL": "my-model"}, {"OR_DISCOVERY_LLM_API_KEY": uuid4().hex}):
            with self.subTest(keys=list(changes)), self.assertRaises(ConfigurationError):
                Settings.from_env(None, {"OR_DISCOVERY_LLM_PROVIDER": "openai-compatible", **changes})

    def test_invalid_urls_are_rejected(self):
        for url in ("file:///tmp/model", "https://user:password@example.test/v1", "https://example.test/v1?token=x", "https://example.test/#fragment", "https://example.test:bad", "not a URL"):
            with self.subTest(url=url), self.assertRaises(ConfigurationError):
                Settings(base_url=url)

    def test_key_is_hidden_from_repr_and_safe_configuration(self):
        token = uuid4().hex
        settings = Settings(provider="openai-compatible", model="configured-model", api_key=token)
        self.assertNotIn(token, repr(settings))
        self.assertNotIn(token, json.dumps(settings.safe_dict()))
        self.assertTrue(settings.safe_dict()["api_key_configured"])


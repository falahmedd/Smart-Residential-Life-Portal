import io
import json
import unittest
from unittest.mock import patch

import ai_service


class OpenRouterEndpointTests(unittest.TestCase):
    def test_generate_uses_openrouter_endpoint_and_existing_settings(self):
        response_body = {
            "choices": [{"message": {"content": '{"ok": true}'}}]
        }
        fake_response = io.BytesIO(json.dumps(response_body).encode("utf-8"))
        fake_response.__enter__ = lambda: fake_response
        fake_response.__exit__ = lambda *args: None

        with patch.object(ai_service, "configuration",
                          return_value={"key": "test-key", "model": "test/free-model:free"}), \
             patch.object(ai_service, "urlopen", return_value=fake_response) as mocked:
            result = ai_service.generate("Return JSON", {"sample": "value"})

        request = mocked.call_args.args[0]
        self.assertEqual(request.full_url,
                         "https://openrouter.ai/api/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        self.assertEqual(request.get_header("Http-referer"), "https://aurak.ac.ae")
        self.assertEqual(result, {"ok": True})
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["model"], "test/free-model:free")
        self.assertEqual(payload["max_tokens"], 1500)
        self.assertNotIn("max_completion_tokens", payload)


if __name__ == "__main__":
    unittest.main()

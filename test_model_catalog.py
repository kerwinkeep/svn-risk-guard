import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

import model_catalog
import system_manager
from risk_evaluator import RiskEvaluator
from svn_listener import SVNCommitInfo


class _FakeResponse:
    def __init__(self, payload: dict):
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class ModelCatalogTests(unittest.TestCase):
    def test_build_models_urls(self):
        self.assertEqual(
            model_catalog.build_models_urls("https://api.deepseek.com"),
            ["https://api.deepseek.com/models", "https://api.deepseek.com/v1/models"],
        )
        self.assertEqual(
            model_catalog.build_models_urls("https://api.openai.com/v1"),
            ["https://api.openai.com/v1/models"],
        )
        self.assertEqual(
            model_catalog.build_models_urls("https://openrouter.ai/api/v1/chat/completions"),
            ["https://openrouter.ai/api/v1/models"],
        )

    def test_parse_deepseek_models_response(self):
        deepseek_payload = {
            "object": "list",
            "data": [
                {
                    "id": "deepseek-flash",
                    "name": "DeepSeek-V4.1-Flash",
                    "effort": {
                        "supported_levels": ["max", "low", "high"],
                        "default_level": "high",
                    },
                },
                {
                    "id": "deepseek-v4-pro",
                    "name": "DeepSeek-V4-Pro",
                    "effort": {
                        "supported_levels": ["low", "high", "max"],
                        "default_level": "high",
                    },
                },
            ],
        }
        with patch.object(model_catalog, "_http_get_json", return_value=deepseek_payload):
            result = model_catalog.resolve_catalog(
                "https://api.deepseek.com", "sk-test", allow_public_catalog=False
            )
        self.assertEqual(result.source, "provider")
        self.assertEqual(result.model_ids(), ["deepseek-flash", "deepseek-v4-pro"])
        levels, default_effort, source, _ = model_catalog.get_model_effort_info(
            result, "deepseek-flash", "https://api.deepseek.com"
        )
        self.assertEqual(levels, ["low", "high", "max"])
        self.assertEqual(default_effort, "high")
        self.assertEqual(source, "provider")

    def test_parse_openrouter_models_response(self):
        or_payload = {
            "data": [
                {
                    "id": "openai/gpt-5.6",
                    "name": "GPT-5.6",
                    "supported_parameters": ["reasoning", "reasoning_effort", "temperature"],
                    "reasoning": {
                        "supported_efforts": ["max", "xhigh", "high", "medium", "low", "none"],
                        "default_effort": "medium",
                    },
                }
            ]
        }
        with patch.object(model_catalog, "_http_get_json", return_value=or_payload):
            result = model_catalog.resolve_catalog(
                "https://openrouter.ai/api/v1", "", allow_public_catalog=False
            )
        levels, default_effort, source, supports_temp = model_catalog.get_model_effort_info(
            result, "openai/gpt-5.6", "https://openrouter.ai/api/v1"
        )
        self.assertEqual(levels, ["none", "low", "medium", "high", "xhigh", "max"])
        self.assertEqual(default_effort, "medium")
        self.assertEqual(source, "provider")
        self.assertTrue(supports_temp)

    def test_enriches_plain_openai_models_from_models_dev(self):
        openai_payload = {
            "data": [
                {"id": "gpt-5.6", "object": "model", "owned_by": "openai"},
                {"id": "gpt-4o-mini", "object": "model", "owned_by": "openai"},
            ]
        }
        models_dev_payload = {
            "openai": {
                "models": {
                    "gpt-5.6": {
                        "name": "GPT-5.6",
                        "reasoning": True,
                        "reasoning_options": [
                            {"type": "effort", "values": ["none", "low", "medium", "high", "xhigh", "max"]}
                        ],
                        "temperature": False,
                    },
                    "gpt-4o-mini": {
                        "name": "GPT-4o mini",
                        "reasoning": False,
                        "temperature": True,
                    },
                }
            }
        }
        with patch.object(model_catalog, "_http_get_json", return_value=openai_payload), patch.object(
            model_catalog, "_load_models_dev_catalog", return_value=models_dev_payload
        ):
            result = model_catalog.resolve_catalog("https://api.openai.com/v1", "sk-test")
        self.assertEqual(result.source, "provider+models.dev")
        levels, _, source, supports_temp = model_catalog.get_model_effort_info(
            result, "gpt-5.6", "https://api.openai.com/v1"
        )
        self.assertEqual(levels, ["none", "low", "medium", "high", "xhigh", "max"])
        self.assertEqual(source, "models.dev")
        self.assertFalse(supports_temp)

        non_reasoning_levels, _, _, non_reasoning_temp = model_catalog.get_model_effort_info(
            result, "gpt-4o-mini", "https://api.openai.com/v1"
        )
        self.assertEqual(non_reasoning_levels, [])
        self.assertTrue(non_reasoning_temp)

    def test_pick_best_effort_maps_aliases_and_preserves_valid(self):
        self.assertEqual(model_catalog.pick_best_effort("max", ["low", "high", "max"]), "max")
        self.assertEqual(model_catalog.pick_best_effort("medium", ["low", "high", "max"]), "high")
        self.assertEqual(model_catalog.pick_best_effort("xhigh", ["low", "high", "max"]), "max")
        self.assertEqual(model_catalog.pick_best_effort("minimal", ["low", "high", "max"]), "low")

    def test_risk_evaluator_sends_reasoning_effort_and_falls_back_on_400(self):
        commit = SVNCommitInfo("project", 42, "user", "", "", diff_text="+val x = 1")
        config = {
            "llm_evaluator": {
                "enabled": True,
                "api_base": "https://api.deepseek.com",
                "api_key": "sk-test",
                "model": "deepseek-flash",
                "thinking_level": "max",
                "temperature": 0.1,
                "full_context_audit": False,
            }
        }
        captured_payloads = []

        def fake_urlopen(req, timeout=120):
            body = json.loads(req.data.decode("utf-8"))
            captured_payloads.append(body)
            if len(captured_payloads) == 1:
                raise urllib.error.HTTPError(
                    req.full_url,
                    400,
                    "Bad Request",
                    hdrs={},
                    fp=io.BytesIO(b'{"error":{"message":"Unknown parameter: reasoning_effort"}}'),
                )
            return _FakeResponse(
                {"choices": [{"message": {"content": "【综合判定】：【无风险】\n【结论】：正常"}}]}
            )

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            result = RiskEvaluator(config).evaluate(commit)

        self.assertEqual(result.highest_level, "NONE")
        self.assertEqual(len(captured_payloads), 2)
        self.assertEqual(captured_payloads[0]["reasoning_effort"], "max")
        self.assertNotIn("reasoning_effort", captured_payloads[1])

    def test_connectivity_probe_sends_reasoning_effort_and_accepts_reasoning_content(self):
        captured = []

        def fake_urlopen(req, timeout=25):
            captured.append(json.loads(req.data.decode("utf-8")))
            return _FakeResponse(
                {"choices": [{"message": {"content": "", "reasoning_content": "thinking..."}}]}
            )

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = system_manager.test_deepseek_api("sk-test", "https://api.deepseek.com", "deepseek-flash", "max")

        self.assertTrue(res["success"])
        self.assertEqual(captured[0]["reasoning_effort"], "max")

    def test_provider_cache_roundtrip_and_freshness(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_path = Path(tmp) / ".provider_models_cache.json"
            with patch.object(model_catalog, "PROVIDER_CACHE_PATH", cache_path):
                sample = model_catalog.CatalogResult(
                    models=[
                        model_catalog.ModelCapabilities(
                            id="deepseek-flash",
                            name="DeepSeek-V4.1-Flash",
                            effort_levels=["low", "high", "max"],
                            default_effort="high",
                            supports_reasoning=True,
                            source="provider",
                        )
                    ],
                    source="provider",
                    provider_id="deepseek",
                )
                model_catalog.save_cached_catalog("https://api.deepseek.com", sample)
                loaded, is_fresh = model_catalog.load_cached_catalog("https://api.deepseek.com/chat/completions")
                self.assertTrue(is_fresh)
                self.assertEqual(loaded.source, "provider")
                self.assertEqual(loaded.model_ids(), ["deepseek-flash"])
                self.assertEqual(loaded.get("deepseek-flash").effort_levels, ["low", "high", "max"])
                # Verify API key is never written into cache file
                raw_text = cache_path.read_text(encoding="utf-8")
                self.assertNotIn("api_key", raw_text)


if __name__ == "__main__":
    unittest.main()

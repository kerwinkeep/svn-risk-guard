"""Dynamic model and reasoning-effort discovery from provider /models APIs and models.dev."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

try:
    from app_version import VERSION
except Exception:
    VERSION = "3.0.0"

BASE_DIR = Path(__file__).resolve().parent
MODELS_DEV_URL = "https://models.dev/api.json"
MODELS_DEV_CACHE_PATH = BASE_DIR / ".models_dev_cache.json"
MODELS_DEV_TTL_SECONDS = 24 * 3600
PROVIDER_CACHE_PATH = BASE_DIR / ".provider_models_cache.json"
PROVIDER_CACHE_TTL_SECONDS = 24 * 3600

EFFORT_ORDER: Tuple[str, ...] = (
    "none",
    "minimal",
    "low",
    "medium",
    "high",
    "xhigh",
    "max",
)
VALID_EFFORTS = set(EFFORT_ORDER)

# Hostname -> models.dev provider id
HOST_TO_MODELS_DEV_PROVIDER: Dict[str, str] = {
    "api.deepseek.com": "deepseek",
    "api.openai.com": "openai",
    "api.anthropic.com": "anthropic",
    "generativelanguage.googleapis.com": "google",
    "openrouter.ai": "openrouter",
    "api.siliconflow.cn": "siliconflow",
    "api.siliconflow.com": "siliconflow",
    "api.moonshot.ai": "moonshotai",
    "api.moonshot.cn": "moonshotai",
    "dashscope.aliyuncs.com": "alibaba",
    "dashscope-intl.aliyuncs.com": "alibaba",
    "api.x.ai": "xai",
    "api.groq.com": "groq",
    "api.together.xyz": "togetherai",
    "open.bigmodel.cn": "zhipuai",
    "ark.cn-beijing.volces.com": "volcengine",
}

DEFAULT_DEEPSEEK_MODELS: Tuple[str, ...] = ("deepseek-flash", "deepseek-v4-pro")
DEFAULT_DEEPSEEK_EFFORTS: Tuple[str, ...] = ("low", "high", "max")
DEFAULT_GENERIC_EFFORTS: Tuple[str, ...] = ("low", "medium", "high")

_MODELS_DEV_MEM_CACHE: Optional[Tuple[float, dict]] = None


@dataclass
class ModelCapabilities:
    """Normalized metadata for a single LLM model."""

    id: str
    name: str = ""
    effort_levels: List[str] = field(default_factory=list)
    default_effort: str = ""
    supports_reasoning: Optional[bool] = None
    supports_temperature: Optional[bool] = None
    source: str = "fallback"  # "provider", "models.dev", "fallback"


@dataclass
class CatalogResult:
    """Result of resolving models and reasoning-effort metadata for an endpoint."""

    models: List[ModelCapabilities] = field(default_factory=list)
    source: str = "fallback"
    provider_id: str = ""
    error: str = ""

    def model_ids(self) -> List[str]:
        return [m.id for m in self.models]

    def get(self, model_id: str) -> Optional[ModelCapabilities]:
        target = (model_id or "").strip()
        if not target:
            return None
        for item in self.models:
            if item.id == target:
                return item
        lower = target.lower()
        for item in self.models:
            if item.id.lower() == lower:
                return item
        return None


def _user_agent() -> str:
    return f"SVN-Risk-Guard/{VERSION}"


def normalize_effort_levels(levels: Sequence[str]) -> List[str]:
    """Deduplicate and sort effort levels into canonical English order."""
    seen = set()
    cleaned: List[str] = []
    for raw in levels or ():
        if not isinstance(raw, str):
            continue
        val = raw.strip().lower()
        if not val or val in seen:
            continue
        seen.add(val)
        cleaned.append(val)
    order_index = {name: idx for idx, name in enumerate(EFFORT_ORDER)}
    cleaned.sort(key=lambda item: (order_index.get(item, 999), item))
    return cleaned


def pick_best_effort(
    current: str,
    supported: Sequence[str],
    default: str = "",
) -> str:
    """Pick a valid effort level preserving current selection when supported."""
    levels = normalize_effort_levels(supported)
    if not levels:
        return ""
    cur = (current or "").strip().lower()
    if cur in levels:
        return cur
    # Closest semantic fallback when switching between e.g. medium <-> high or xhigh <-> max
    aliases = {
        "minimal": ("low", "none"),
        "medium": ("high", "low"),
        "xhigh": ("max", "high"),
        "max": ("xhigh", "high"),
        "none": ("minimal", "low"),
    }
    for candidate in aliases.get(cur, ()):
        if candidate in levels:
            return candidate
    if default and default.strip().lower() in levels:
        return default.strip().lower()
    if "high" in levels:
        return "high"
    return levels[-1]


def build_models_urls(api_base: str) -> List[str]:
    """Build candidate /models URLs for an OpenAI-compatible api_base."""
    base = (api_base or "https://api.deepseek.com").strip().rstrip("/")
    for suffix in ("/chat/completions", "/completions", "/responses"):
        if base.endswith(suffix):
            base = base[: -len(suffix)].rstrip("/")
            break
    if not base:
        base = "https://api.deepseek.com"
    if base.endswith("/models"):
        return [base]
    # If base already has a version path segment like /v1, /v3, /v4, /api/v1
    if re.search(r"/v\d+$", base):
        return [f"{base}/models"]
    # Try direct /models first (e.g. DeepSeek https://api.deepseek.com/models),
    # then fallback to /v1/models (standard OpenAI-compatible gateways).
    return [f"{base}/models", f"{base}/v1/models"]


def _cache_key_for_base(api_base: str) -> str:
    base = (api_base or "https://api.deepseek.com").strip().rstrip("/").lower()
    for suffix in ("/chat/completions", "/completions", "/responses", "/models"):
        if base.endswith(suffix):
            base = base[: -len(suffix)].rstrip("/")
    return base or "https://api.deepseek.com"


def _serialize_catalog(result: CatalogResult) -> dict:
    return {
        "updated_at": time.time(),
        "source": result.source,
        "provider_id": result.provider_id,
        "models": [
            {
                "id": m.id,
                "name": m.name,
                "effort_levels": list(m.effort_levels),
                "default_effort": m.default_effort,
                "supports_reasoning": m.supports_reasoning,
                "supports_temperature": m.supports_temperature,
                "source": m.source,
            }
            for m in result.models
        ],
    }


def _deserialize_catalog(entry: dict) -> Optional[CatalogResult]:
    if not isinstance(entry, dict):
        return None
    raw_models = entry.get("models")
    if not isinstance(raw_models, list) or not raw_models:
        return None
    models: List[ModelCapabilities] = []
    for item in raw_models:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        models.append(
            ModelCapabilities(
                id=str(item["id"]),
                name=str(item.get("name") or ""),
                effort_levels=normalize_effort_levels(item.get("effort_levels") or []),
                default_effort=str(item.get("default_effort") or ""),
                supports_reasoning=item.get("supports_reasoning"),
                supports_temperature=item.get("supports_temperature"),
                source=str(item.get("source") or entry.get("source") or "provider"),
            )
        )
    if not models:
        return None
    return CatalogResult(
        models=models,
        source=str(entry.get("source") or "provider"),
        provider_id=str(entry.get("provider_id") or ""),
        error="",
    )


def load_cached_catalog(
    api_base: str = "https://api.deepseek.com",
    current_model: str = "",
) -> Tuple[CatalogResult, bool]:
    """Load locally cached catalog for api_base.

    Returns (catalog, is_fresh). If no cache exists, returns offline fallback and False.
    """
    key = _cache_key_for_base(api_base)
    if PROVIDER_CACHE_PATH.is_file():
        try:
            all_cache = json.loads(PROVIDER_CACHE_PATH.read_text(encoding="utf-8"))
            entry = all_cache.get(key) if isinstance(all_cache, dict) else None
            catalog = _deserialize_catalog(entry)
            if catalog is not None:
                updated_at = float(entry.get("updated_at") or 0)
                is_fresh = (time.time() - updated_at) < PROVIDER_CACHE_TTL_SECONDS
                return catalog, is_fresh
        except Exception:
            pass
    return get_fallback_catalog(api_base, current_model), False


def save_cached_catalog(api_base: str, result: CatalogResult) -> None:
    """Persist a resolved non-fallback catalog locally (without storing any API keys)."""
    if not result or not result.models or result.source == "fallback":
        return
    key = _cache_key_for_base(api_base)
    all_cache: dict = {}
    if PROVIDER_CACHE_PATH.is_file():
        try:
            loaded = json.loads(PROVIDER_CACHE_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                all_cache = loaded
        except Exception:
            all_cache = {}
    all_cache[key] = _serialize_catalog(result)
    try:
        PROVIDER_CACHE_PATH.write_text(
            json.dumps(all_cache, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\r\n",
        )
    except Exception:
        pass


def _http_get_json(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 12):
    req_headers = {"User-Agent": _user_agent(), "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse_provider_model_item(item: dict) -> Optional[ModelCapabilities]:
    """Parse one model entry from a provider's /models response."""
    if not isinstance(item, dict):
        return None
    model_id = str(item.get("id") or "").strip()
    if not model_id:
        return None

    name = str(item.get("name") or "").strip()
    effort_levels: List[str] = []
    default_effort = ""
    supports_reasoning: Optional[bool] = None
    supports_temperature: Optional[bool] = None

    # 1. DeepSeek /models format: {"effort": {"supported_levels": [...], "default_level": "high"}}
    effort_obj = item.get("effort")
    if isinstance(effort_obj, dict):
        raw_levels = effort_obj.get("supported_levels") or effort_obj.get("levels") or []
        effort_levels = normalize_effort_levels(raw_levels)
        default_effort = str(effort_obj.get("default_level") or "").strip().lower()
        if effort_levels:
            supports_reasoning = True

    # 2. OpenRouter /api/v1/models format: {"reasoning": {"supported_efforts": [...], "default_effort": "..."}}
    reasoning_obj = item.get("reasoning")
    if not effort_levels and isinstance(reasoning_obj, dict):
        raw_levels = (
            reasoning_obj.get("supported_efforts")
            or reasoning_obj.get("effort_levels")
            or reasoning_obj.get("values")
            or []
        )
        effort_levels = normalize_effort_levels(raw_levels)
        default_effort = str(reasoning_obj.get("default_effort") or "").strip().lower()
        if effort_levels or reasoning_obj.get("default_enabled") is True or reasoning_obj.get("mandatory") is True:
            supports_reasoning = True
    elif isinstance(reasoning_obj, bool):
        supports_reasoning = reasoning_obj

    # 3. Generic / gateway extensions: supported_efforts / reasoning_effort_levels / reasoning_options
    if not effort_levels:
        for key in ("supported_efforts", "reasoning_effort_levels", "effort_levels"):
            if isinstance(item.get(key), list):
                effort_levels = normalize_effort_levels(item[key])
                if effort_levels:
                    supports_reasoning = True
                    break

    if not effort_levels and isinstance(item.get("reasoning_options"), list):
        effort_levels = _extract_effort_from_reasoning_options(item["reasoning_options"])
        if effort_levels:
            supports_reasoning = True

    # 4. supported_parameters (e.g. OpenRouter)
    supported_params = item.get("supported_parameters")
    if isinstance(supported_params, list):
        params_set = {str(p).strip().lower() for p in supported_params}
        if "temperature" in params_set:
            supports_temperature = True
        if supports_reasoning is None and ("reasoning" in params_set or "reasoning_effort" in params_set):
            supports_reasoning = True

    if default_effort and effort_levels and default_effort not in effort_levels:
        default_effort = ""

    return ModelCapabilities(
        id=model_id,
        name=name,
        effort_levels=effort_levels,
        default_effort=default_effort,
        supports_reasoning=supports_reasoning,
        supports_temperature=supports_temperature,
        source="provider" if effort_levels else "provider",
    )


def fetch_provider_models(
    api_base: str,
    api_key: str = "",
    timeout: int = 12,
) -> Tuple[List[ModelCapabilities], str]:
    """Query the configured provider's /models endpoint. Returns (models, error_message)."""
    headers: Dict[str, str] = {}
    if api_key and api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"

    last_error = ""
    for url in build_models_urls(api_base):
        try:
            payload = _http_get_json(url, headers=headers, timeout=timeout)
            raw_list = payload.get("data") if isinstance(payload, dict) else payload
            if not isinstance(raw_list, list):
                last_error = f"接口返回格式不含模型列表 ({url})"
                continue
            models: List[ModelCapabilities] = []
            seen = set()
            for entry in raw_list:
                cap = parse_provider_model_item(entry)
                if cap and cap.id not in seen:
                    seen.add(cap.id)
                    models.append(cap)
            if models:
                return models, ""
            last_error = f"模型列表为空 ({url})"
        except urllib.error.HTTPError as exc:
            last_error = f"HTTP {exc.code} ({url})"
            # 401/403 means auth failed; no need to retry another path
            if exc.code in (401, 403):
                break
        except Exception as exc:
            last_error = f"{exc} ({url})"
    return [], last_error


def _extract_effort_from_reasoning_options(options) -> List[str]:
    if not isinstance(options, list):
        return []
    for opt in options:
        if isinstance(opt, dict) and opt.get("type") == "effort":
            values = opt.get("values") or opt.get("levels") or []
            return normalize_effort_levels(values)
    return []


def _load_models_dev_catalog(timeout: int = 12, force_refresh: bool = False) -> Optional[dict]:
    """Load models.dev api.json with in-memory + local disk cache."""
    global _MODELS_DEV_MEM_CACHE
    now = time.time()

    if not force_refresh and _MODELS_DEV_MEM_CACHE is not None:
        ts, data = _MODELS_DEV_MEM_CACHE
        if now - ts < MODELS_DEV_TTL_SECONDS:
            return data

    if not force_refresh and MODELS_DEV_CACHE_PATH.is_file():
        try:
            mtime = MODELS_DEV_CACHE_PATH.stat().st_mtime
            if now - mtime < MODELS_DEV_TTL_SECONDS:
                data = json.loads(MODELS_DEV_CACHE_PATH.read_text(encoding="utf-8"))
                if isinstance(data, dict) and data:
                    _MODELS_DEV_MEM_CACHE = (mtime, data)
                    return data
        except Exception:
            pass

    try:
        data = _http_get_json(MODELS_DEV_URL, timeout=timeout)
        if isinstance(data, dict) and data:
            _MODELS_DEV_MEM_CACHE = (now, data)
            try:
                MODELS_DEV_CACHE_PATH.write_text(
                    json.dumps(data, ensure_ascii=False),
                    encoding="utf-8",
                    newline="\r\n",
                )
            except Exception:
                pass
            return data
    except Exception:
        # Stale disk cache is still better than nothing when offline
        if MODELS_DEV_CACHE_PATH.is_file():
            try:
                data = json.loads(MODELS_DEV_CACHE_PATH.read_text(encoding="utf-8"))
                if isinstance(data, dict) and data:
                    return data
            except Exception:
                pass
    return None


def match_models_dev_provider(api_base: str, catalog: Optional[dict] = None) -> str:
    """Match an api_base URL to a models.dev provider identifier."""
    parsed = urllib.parse.urlparse((api_base or "").strip())
    host = (parsed.hostname or "").lower()
    if host in HOST_TO_MODELS_DEV_PROVIDER:
        return HOST_TO_MODELS_DEV_PROVIDER[host]

    if catalog and host:
        norm_base = (api_base or "").strip().rstrip("/").lower()
        for pid, pdata in catalog.items():
            if not isinstance(pdata, dict):
                continue
            papi = str(pdata.get("api") or "").strip().rstrip("/").lower()
            if not papi:
                continue
            if papi == norm_base or urllib.parse.urlparse(papi).hostname == host:
                return pid
    return ""


def _parse_models_dev_entry(model_id: str, raw: dict) -> ModelCapabilities:
    effort_levels = _extract_effort_from_reasoning_options(raw.get("reasoning_options"))
    supports_reasoning = raw.get("reasoning") if isinstance(raw.get("reasoning"), bool) else (True if effort_levels else None)
    supports_temperature = raw.get("temperature") if isinstance(raw.get("temperature"), bool) else None
    default_effort = "high" if "high" in effort_levels else (effort_levels[-1] if effort_levels else "")
    return ModelCapabilities(
        id=model_id,
        name=str(raw.get("name") or "").strip(),
        effort_levels=effort_levels,
        default_effort=default_effort,
        supports_reasoning=supports_reasoning,
        supports_temperature=supports_temperature,
        source="models.dev",
    )


def _lookup_models_dev_model(
    catalog: dict,
    provider_id: str,
    model_id: str,
) -> Optional[ModelCapabilities]:
    if not catalog or not model_id:
        return None
    candidates: List[str] = []
    if provider_id and provider_id in catalog:
        candidates.append(provider_id)
    # Also check common direct providers if custom gateway proxies upstream model names
    for fallback_pid in ("deepseek", "openai", "anthropic", "google", "openrouter"):
        if fallback_pid in catalog and fallback_pid not in candidates:
            candidates.append(fallback_pid)

    target = model_id.strip()
    target_lower = target.lower()
    stripped_prefix = target.split("/", 1)[-1] if "/" in target else target

    for pid in candidates:
        models_map = (catalog.get(pid) or {}).get("models")
        if not isinstance(models_map, dict):
            continue
        for key in (target, stripped_prefix):
            if key in models_map and isinstance(models_map[key], dict):
                return _parse_models_dev_entry(target, models_map[key])
        for mid, raw in models_map.items():
            if mid.lower() in (target_lower, stripped_prefix.lower()) and isinstance(raw, dict):
                return _parse_models_dev_entry(target, raw)
    return None


def get_fallback_catalog(api_base: str = "https://api.deepseek.com", current_model: str = "") -> CatalogResult:
    """Return immediate offline fallback capabilities without network access."""
    provider_id = match_models_dev_provider(api_base)
    models: List[ModelCapabilities] = []
    if provider_id == "deepseek" or not provider_id:
        for mid in DEFAULT_DEEPSEEK_MODELS:
            models.append(
                ModelCapabilities(
                    id=mid,
                    effort_levels=list(DEFAULT_DEEPSEEK_EFFORTS),
                    default_effort="high",
                    supports_reasoning=True,
                    supports_temperature=True,
                    source="fallback",
                )
            )
    cur = (current_model or "").strip()
    if cur and not any(m.id == cur for m in models):
        efforts = list(DEFAULT_DEEPSEEK_EFFORTS if provider_id == "deepseek" else DEFAULT_GENERIC_EFFORTS)
        models.insert(
            0,
            ModelCapabilities(
                id=cur,
                effort_levels=efforts,
                default_effort="high",
                supports_reasoning=None,
                supports_temperature=None,
                source="fallback",
            ),
        )
    return CatalogResult(models=models, source="fallback", provider_id=provider_id)


def resolve_catalog(
    api_base: str = "https://api.deepseek.com",
    api_key: str = "",
    current_model: str = "",
    allow_public_catalog: bool = True,
    force_refresh: bool = False,
    timeout: int = 12,
) -> CatalogResult:
    """Resolve available models and reasoning-effort options.

    Resolution priority:
    1. Provider's own /models endpoint (authoritative for available model IDs, and
       provides exact effort levels for providers like DeepSeek and OpenRouter).
    2. Public models.dev catalog (enriches effort levels / temperature support when
       the provider's /models response omits them, or lists known models if /models
       is unavailable without a key).
    3. Offline fallback defaults.
    """
    provider_models, provider_err = fetch_provider_models(api_base, api_key, timeout=timeout)

    md_catalog: Optional[dict] = None
    provider_id = match_models_dev_provider(api_base)

    needs_enrichment = bool(provider_models) and any(not m.effort_levels for m in provider_models)
    if allow_public_catalog and (not provider_models or needs_enrichment):
        md_catalog = _load_models_dev_catalog(timeout=timeout, force_refresh=force_refresh)
        if not provider_id and md_catalog:
            provider_id = match_models_dev_provider(api_base, md_catalog)

    if provider_models:
        enriched_any = False
        if md_catalog:
            for item in provider_models:
                if item.effort_levels:
                    continue
                md_info = _lookup_models_dev_model(md_catalog, provider_id, item.id)
                if md_info:
                    item.effort_levels = md_info.effort_levels
                    item.default_effort = md_info.default_effort
                    if item.supports_reasoning is None:
                        item.supports_reasoning = md_info.supports_reasoning
                    if item.supports_temperature is None:
                        item.supports_temperature = md_info.supports_temperature
                    if not item.name and md_info.name:
                        item.name = md_info.name
                    if md_info.effort_levels:
                        item.source = "models.dev"
                        enriched_any = True
        source = "provider+models.dev" if enriched_any else "provider"
        result = CatalogResult(
            models=provider_models,
            source=source,
            provider_id=provider_id,
            error="",
        )
        save_cached_catalog(api_base, result)
        return result

    # Provider /models failed — fallback to models.dev for matched provider
    if md_catalog and provider_id and provider_id in md_catalog:
        raw_models = (md_catalog.get(provider_id) or {}).get("models") or {}
        if isinstance(raw_models, dict) and raw_models:
            # Prefer reasoning models first, then alphabetically
            parsed = [
                _parse_models_dev_entry(mid, raw)
                for mid, raw in raw_models.items()
                if isinstance(raw, dict)
            ]
            parsed.sort(key=lambda m: (0 if m.effort_levels else (1 if m.supports_reasoning else 2), m.id))
            result = CatalogResult(
                models=parsed,
                source="models.dev",
                provider_id=provider_id,
                error=provider_err,
            )
            save_cached_catalog(api_base, result)
            return result

    cached, _ = load_cached_catalog(api_base, current_model)
    if cached.source != "fallback":
        cached.error = provider_err
        return cached

    fallback = get_fallback_catalog(api_base, current_model)
    fallback.error = provider_err
    return fallback


def get_model_effort_info(
    catalog: Optional[CatalogResult],
    model_id: str,
    api_base: str = "https://api.deepseek.com",
) -> Tuple[List[str], str, str, Optional[bool]]:
    """Return (effort_levels, default_effort, source, supports_temperature) for a model."""
    provider_id = match_models_dev_provider(api_base)
    cap = catalog.get(model_id) if catalog else None
    if cap is not None:
        if cap.effort_levels:
            return (
                list(cap.effort_levels),
                cap.default_effort or ("high" if "high" in cap.effort_levels else cap.effort_levels[-1]),
                cap.source,
                cap.supports_temperature,
            )
        if cap.supports_reasoning is False:
            return ([], "", cap.source, cap.supports_temperature)

    # Fallback defaults when model metadata doesn't specify efforts
    if provider_id == "deepseek":
        return (list(DEFAULT_DEEPSEEK_EFFORTS), "high", "fallback", True)
    return (list(DEFAULT_GENERIC_EFFORTS), "high", "fallback", None)

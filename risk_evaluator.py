import os
import re
import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from svn_listener import SVNCommitInfo
from code_slicer import CodeSlicer

@dataclass
class RiskItem:
    category: str
    level: str  # HIGH, MEDIUM, LOW, INFO
    title: str
    description: str
    file_path: Optional[str] = None
    line_number: Optional[int] = None

@dataclass
class RiskAssessmentResult:
    has_risk: bool
    highest_level: str  # HIGH, MEDIUM, LOW, NONE
    risks: List[RiskItem] = field(default_factory=list)
    ai_summary: Optional[str] = None

class RiskEvaluator:
    """结合规则引擎与 DeepSeek AI 状态推演的代码风险评估引擎"""

    def __init__(self, config: dict):
        self.config = config
        self.rules_config = config.get("rules", {})
        self.llm_config = config.get("llm_evaluator", {})
        self.ai_rules_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ai_rules.md")
        self.request_timeout = self.llm_config.get("request_timeout", 120)

    def _load_ai_rules_text(self) -> str:
        if os.path.exists(self.ai_rules_path):
            try:
                with open(self.ai_rules_path, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception:
                pass
        return ""

    def evaluate(self, commit_info: SVNCommitInfo) -> RiskAssessmentResult:
        risks = []
        
        # 1. 静态规则扫描 (降低普通项为 INFO)
        for cf in commit_info.changed_files:
            f_path = cf["path"]
            if any(re.search(p, f_path, re.IGNORECASE) for p in self.rules_config.get("sensitive_path_patterns", [])):
                risks.append(RiskItem(category="PATH", level="INFO", title="敏感文件变更", description=f"修改了敏感路径文件: {f_path}", file_path=f_path))

        # 2. 调用 DeepSeek 大模型深度审计
        ai_summary = ""
        highest_level = "NONE"

        if self.llm_config.get("enabled", True):
            ai_summary = self._call_live_llm_audit(commit_info)
            
            verdict = re.search(r"^[ \t]*(?:\*\*)?【综合判定】\s*[:：]\s*【(高风险|中风险|无风险|未完成)】",
                                ai_summary, re.MULTILINE)
            levels = {"高风险": "HIGH", "中风险": "MEDIUM", "无风险": "NONE", "未完成": "INCOMPLETE"}
            highest_level = levels[verdict.group(1)] if verdict else "INCOMPLETE"
            if highest_level in ("HIGH", "MEDIUM"):
                risks.append(RiskItem(category="AI_AUDIT", level=highest_level,
                                      title="DeepSeek 风险审计", description="AI 审计发现潜在代码风险"))

        has_risk = highest_level in ("HIGH", "MEDIUM")
        return RiskAssessmentResult(
            has_risk=has_risk,
            highest_level=highest_level,
            risks=risks,
            ai_summary=ai_summary
        )

    def _call_live_llm_audit(self, commit_info: SVNCommitInfo) -> str:
        api_base = self.llm_config.get("api_base", "https://api.deepseek.com").rstrip('/')
        model = self.llm_config.get("model", "deepseek-flash")
        thinking_level = (self.llm_config.get("thinking_level") or "").strip().lower()
        api_key = self.llm_config.get("api_key", "")
        temperature = self.llm_config.get("temperature", 0.1)

        if not api_base.endswith("/chat/completions"):
            endpoint = f"{api_base}/v1/chat/completions" if not api_base.endswith("/v1") else f"{api_base}/chat/completions"
        else:
            endpoint = api_base

        ai_rules_text = self._load_ai_rules_text()
        full_context_text = ""
        if commit_info.revision == 0 and self.llm_config.get("full_context_audit", True):
            full_context_text = self._fetch_full_file_contexts(commit_info)
        diff = commit_info.diff_text
        if len(diff) > 24000:
            diff = diff[:24000] + "\n（Diff 已截断，仅可根据提供的变更判断）"

        effort_label = thinking_level or "default"
        prompt = f"""你现在是专业代码安全与质量审计智能体。你的使命是【精准把关监控，杜绝虚假报警，只有当代码存在真正 Bug、安全漏洞或违反审计规则的隐患时才标高风险；若代码合规正常，必须明确判定为无风险】。

--- 核心规范参考 (ai_rules.md) ---
{ai_rules_text}
--------------------------------------------------

🎯 专项核查目标（当前 reasoning_effort：【{effort_label}】，请严格按以下四步推理）：
- 【Step 1 状态流与入口追踪】：追踪本次变更涉及的核心入口、状态流转、回调链路及资源生命周期。
- 【Step 2 负向反例推演 (Counter-Example)】：结合 `ai_rules.md` 逐项验证边界条件、失败分支与并发场景，明确区分合规业务逻辑与真实隐患。
- 【Step 3 规则交叉自核】：核查是否违反 `ai_rules.md` 中的强制规范、安全凭证要求或资源释放要求。
- 【Step 4 判定结论与重构】：如果代码逻辑合规无隐患，请在【综合判定】中明确标记【无风险】；只有存在确凿 Bug 或违反规则的隐患时才标【高风险】或【中风险】。

⚠️ 必须严格按以下 5 个标题输出（严禁输出任何多余的自我推理废话）：

【综合判定】：【无风险】、【高风险】、【中风险】 或 【未完成】（缺少足够证据时标【未完成】，可审查且无隐患时标【无风险】，确凿 Bug 或严重违规时标【高风险】）
【结论】：1-2 句极其精炼的核心总结，直接说明代码是否存在隐患
【修复与重构建议】：如无隐患请直接写“当前代码合规，无需修改”，若有隐患请给出对比或修改后的代码块（格式：```kotlin ... ```）
【代码变动与隐患分析】：详细说明分析逻辑、合规论证或负向反例推演
【匹配规则】：对应违反的 ai_rules.md 规则名称（如无违规请写“无违规匹配”，统一放在最后说明）

本次提交的代码 Diff：
{diff if diff else '（无文本 Diff）'}

项目核心代码高信噪比切片：
{full_context_text if full_context_text else '（未提取到文件上下文）'}
"""
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "SVN-Risk-Guard",
        }

        data = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
        }
        if thinking_level:
            data["reasoning_effort"] = thinking_level

        try:
            resp_data = self._post_chat_completion(endpoint, headers, data)
            content = resp_data["choices"][0]["message"]["content"] or ""
            return f"[AI Audit ({model} | reasoning_effort: {effort_label})]:\n{content}"
        except Exception as e:
            logging.error(f"Live LLM audit request failed: {e}")
            return f"[AI Audit ({model})]:\n【综合判定】：【未完成】\n【结论】：AI 通信超时或异常，本次未得到审计结论。\n【代码变动与隐患分析】：{e}"

    def _post_chat_completion(self, endpoint: str, headers: dict, payload: dict) -> dict:
        body_payload = dict(payload)
        for _ in range(3):
            req = urllib.request.Request(
                endpoint,
                data=json.dumps(body_payload).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=self.request_timeout) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as err:
                if err.code != 400:
                    raise
                err_text = ""
                try:
                    err_text = err.read().decode("utf-8", errors="replace")
                except Exception:
                    pass
                lower = err_text.lower()
                if "reasoning_effort" in body_payload and (
                    "reasoning_effort" in lower or "unknown" in lower or "unsupported" in lower or "extra" in lower
                ):
                    logging.warning("Provider rejected reasoning_effort; retrying without it: %s", err_text[:200])
                    body_payload.pop("reasoning_effort", None)
                    continue
                if "temperature" in body_payload and "temperature" in lower:
                    logging.warning("Provider rejected temperature; retrying without it: %s", err_text[:200])
                    body_payload.pop("temperature", None)
                    continue
                raise RuntimeError(f"HTTP 400: {err_text or err}") from err
        raise RuntimeError("LLM request failed after parameter fallback")

    def _fetch_full_file_contexts(self, commit_info: SVNCommitInfo) -> str:
        slices = []
        for cf in commit_info.changed_files[:3]:
            rel_p = cf["path"].replace("/", os.sep).lstrip(os.sep)
            abs_p = os.path.join(commit_info.repo_path, rel_p)
            if os.path.exists(abs_p):
                content = CodeSlicer.slice_ad_related_code(abs_p)
                if content:
                    slices.append(f"=== File: {rel_p} ===\n{content}")
        return "\n\n".join(slices)

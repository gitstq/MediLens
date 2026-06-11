"""
医镜 (MediLens) - GLM-5.1 文本分析引擎

核心分析模块，提供与智谱 GLM API 的异步交互能力，
支持医疗文本分析、实体提取、PHI 检测等功能。
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, TypeVar

import httpx

from medilens.config import Settings

T = TypeVar("T")

# ---- System Prompts ----

ENTITY_SYSTEM_PROMPT = """你是一位资深的中文医疗 NLP 专家。你的任务是从输入的医疗文本中精确提取医学实体。

请提取以下类型的医疗实体：
- DISEASE: 疾病名称（如：糖尿病、高血压、新型冠状病毒肺炎）
- SYMPTOM: 临床症状（如：发热、咳嗽、腹痛）
- DRUG: 药物名称（如：阿莫西林、二甲双胍）
- EXAMINATION: 检查项目（如：血常规、CT、心电图）
- TREATMENT: 治疗方案（如：化疗、手术切除）
- ANATOMY: 解剖部位（如：肺部、心脏、肝脏）
- PROCEDURE: 手术操作（如：阑尾切除术）
- MEASUREMENT: 医学度量值（如：38.5℃、120/80mmHg）
- DEPARTMENT: 科室名称（如：内科、外科）
- LAB_INDICATOR: 检验指标名称（如：白细胞计数、血糖）
- TCM_TERM: 中医术语（如：气血两虚、阴阳失调）
- ALLERGEN: 过敏原
- FAMILY_HISTORY: 家族病史

请以 JSON 格式输出，格式如下：
```json
{
  "entities": [
    {"text": "实体原文", "label": "实体类型", "confidence": 0.95, "start": 起始索引, "end": 结束索引}
  ]
}
```

注意：
1. start 和 end 是实体在原文中的字符索引（UTF-8 编码）
2. confidence 介于 0.0 和 1.0 之间
3. 不要遗漏任何医学实体
4. 只提取医疗相关实体"""

PHI_SYSTEM_PROMPT = """你是一位医疗数据合规专家。你的任务是从输入的医疗文本中检测所有受保护健康信息 (PHI) / 个人身份信息 (PII)。

请检测以下类别的敏感信息：
- NAME: 患者姓名、医生姓名
- ID_CARD: 中国大陆居民身份证号
- PHONE: 手机号码
- ADDRESS: 详细住址
- EMAIL: 电子邮箱
- MEDICAL_RECORD_NO: 病历号、住院号
- HEALTH_INSURANCE_NO: 医保卡号
- DATE: 日期（出生日期、就诊日期等）
- AGE: 年龄
- EMERGENCY_CONTACT: 紧急联系人
- WEIXIN: 微信/QQ等社交账号
- GENETIC_DATA: 基因检测数据
- BIOMETRIC: 生物特征数据

请以 JSON 格式输出：
```json
{
  "entities": [
    {"text": "敏感信息原文", "category": "类别", "confidence": 0.95, "start": 起始索引, "end": 结束索引}
  ]
}
```

注意：只检测真实的 PHI/PII 信息，不要误报正常医疗内容。"""


class GLMClientError(Exception):
    """GLM API 调用相关错误的基类。"""


class GLMClientAuthError(GLMClientError):
    """API 认证错误。"""


class GLMClientRateLimitError(GLMClientError):
    """API 限流错误。"""


class GLMClientTimeoutError(GLMClientError):
    """API 请求超时错误。"""


class GLMClient:
    """GLM-5.1 API 客户端。

    封装与智谱开放平台 API 的交互，提供同步和异步调用方式，
    支持自动重试、错误处理和 Token 计数。

    Args:
        settings: 配置对象

    Examples:
        >>> client = GLMClient(Settings(api_key="your-key"))
        >>> result = client.analyze_medical_text("患者发热38.5℃三天")
    """

    def __init__(self, settings: Settings) -> None:
        settings.validate()
        self._settings = settings
        self._api_key = settings.api_key
        self._api_base = settings.api_base.rstrip("/")
        self._model = settings.model
        self._temperature = settings.temperature
        self._max_tokens = settings.max_tokens
        self._timeout = settings.timeout
        self._max_retries = settings.max_retries

        # API 端点
        self._chat_endpoint = f"{self._api_base}/chat/completions"

    @property
    def model(self) -> str:
        """当前使用的模型名称。"""
        return self._model

    @property
    def settings(self) -> Settings:
        """配置对象。"""
        return self._settings

    # ---- 核心 API 调用 ----

    def _call_glm(
        self,
        messages: List[Dict[str, str]],
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        response_format: Optional[Dict[str, str]] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """调用 GLM Chat Completion API（同步）。

        Args:
            messages: 消息列表
            temperature: 生成温度，覆盖默认值
            max_tokens: 最大 Token 数，覆盖默认值
            response_format: 响应格式约束
            **kwargs: 额外参数

        Returns:
            API 原始返回的 JSON 字典

        Raises:
            GLMClientAuthError: API 密钥无效或权限不足
            GLMClientRateLimitError: 请求频率超限
            GLMClientTimeoutError: 请求超时
            GLMClientError: 其他 API 错误
        """
        payload = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature if temperature is not None else self._temperature,
            "max_tokens": max_tokens if max_tokens is not None else self._max_tokens,
        }

        if response_format:
            payload["response_format"] = response_format

        payload.update(kwargs)

        last_exception: Optional[Exception] = None

        for attempt in range(1, self._max_retries + 1):
            try:
                with httpx.Client(timeout=httpx.Timeout(self._timeout)) as client:
                    response = client.post(
                        self._chat_endpoint,
                        headers=self._build_headers(),
                        json=payload,
                    )

                if response.status_code == 200:
                    return response.json()

                self._handle_error(response.status_code, response.text)

            except httpx.TimeoutException as exc:
                last_exception = GLMClientTimeoutError(
                    f"请求超时 (尝试 {attempt}/{self._max_retries}): {exc}"
                )
            except httpx.HTTPStatusError as exc:
                last_exception = GLMClientError(
                    f"HTTP 错误 (尝试 {attempt}/{self._max_retries}): {exc}"
                )
            except httpx.RequestError as exc:
                last_exception = GLMClientError(
                    f"请求失败 (尝试 {attempt}/{self._max_retries}): {exc}"
                )

            if attempt < self._max_retries:
                sleep_time = 2 ** attempt  # 指数退避
                time.sleep(sleep_time)

        raise GLMClientError(f"API 调用在 {self._max_retries} 次尝试后仍然失败") from last_exception

    async def _call_glm_async(
        self,
        messages: List[Dict[str, str]],
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        response_format: Optional[Dict[str, str]] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """调用 GLM Chat Completion API（异步）。

        参数同 _call_glm。
        """
        payload = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature if temperature is not None else self._temperature,
            "max_tokens": max_tokens if max_tokens is not None else self._max_tokens,
        }

        if response_format:
            payload["response_format"] = response_format

        payload.update(kwargs)

        last_exception: Optional[Exception] = None

        for attempt in range(1, self._max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(self._timeout)) as client:
                    response = await client.post(
                        self._chat_endpoint,
                        headers=self._build_headers(),
                        json=payload,
                    )

                if response.status_code == 200:
                    return response.json()

                self._handle_error(response.status_code, response.text)

            except httpx.TimeoutException as exc:
                last_exception = GLMClientTimeoutError(
                    f"请求超时 (尝试 {attempt}/{self._max_retries}): {exc}"
                )
            except httpx.HTTPStatusError as exc:
                last_exception = GLMClientError(
                    f"HTTP 错误 (尝试 {attempt}/{self._max_retries}): {exc}"
                )
            except httpx.RequestError as exc:
                last_exception = GLMClientError(
                    f"请求失败 (尝试 {attempt}/{self._max_retries}): {exc}"
                )

            if attempt < self._max_retries:
                await asyncio.sleep(2 ** attempt)

        raise GLMClientError(f"API 调用在 {self._max_retries} 次尝试后仍然失败") from last_exception

    def _build_headers(self) -> Dict[str, str]:
        """构建 API 请求头。"""
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "User-Agent": f"MediLens/0.1.0",
        }

    @staticmethod
    def _handle_error(status_code: int, body: str) -> None:
        """根据 HTTP 状态码抛出对应的异常。"""
        if status_code == 401:
            raise GLMClientAuthError(
                f"API 认证失败 (401)：请检查 API 密钥是否正确。响应: {body}"
            )
        if status_code == 429:
            raise GLMClientRateLimitError(
                f"API 请求频率超限 (429)：请稍后重试。响应: {body}"
            )
        if status_code == 500:
            raise GLMClientError(f"GLM API 服务器内部错误 (500): {body}")
        if status_code == 503:
            raise GLMClientError(f"GLM API 服务暂不可用 (503): {body}")

        raise GLMClientError(f"API 返回异常状态码 {status_code}: {body}")

    # ---- 文本分析接口 ----

    def analyze_medical_text(
        self,
        text: str,
        *,
        system_prompt: Optional[str] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """通用医疗文本分析。

        使用指定的 system prompt 对医疗文本进行分析。

        Args:
            text: 输入的中文医疗文本
            system_prompt: 自定义分析指令，使用默认医疗分析 prompt
            **kwargs: 额外参数

        Returns:
            分析结果字典，包含 entities 列表和原始响应
        """
        prompt = system_prompt or ENTITY_SYSTEM_PROMPT

        raw = self._call_glm(
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": f"请分析以下医疗文本：\n\n{text}"},
            ],
            response_format={"type": "json_object"},
            **kwargs,
        )

        return self._extract_entities_from_response(raw, text)

    def extract_entities(
        self,
        text: str,
        *,
        system_prompt: Optional[str] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """从医疗文本中提取医学实体（analyze_medical_text 的别名）。

        Args:
            text: 输入文本
            system_prompt: 自定义 prompt
            **kwargs: 额外参数

        Returns:
            实体提取结果字典
        """
        return self.analyze_medical_text(text, system_prompt=system_prompt, **kwargs)

    def _extract_entities_from_response(self, raw: Any, text: str) -> Dict[str, Any]:
        """从 API 返回中解析出实体列表。"""
        entities: List[Dict[str, Any]] = []

        try:
            content = raw
            if isinstance(raw, dict):
                if "choices" in raw:
                    content = raw["choices"][0]["message"]["content"]
                elif "content" in raw:
                    content = raw["content"]

            if isinstance(content, str):
                # 尝试提取 markdown 代码块中的 JSON
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()

                data = json.loads(content)
            elif isinstance(content, dict):
                data = content
            else:
                data = {"entities": []}

            raw_entities = data.get("entities", [])
            for ent in raw_entities:
                entity = {
                    "text": ent.get("text", ""),
                    "label": ent.get("label", "OTHER"),
                    "confidence": float(ent.get("confidence", 1.0)),
                    "start": int(ent.get("start", 0)),
                    "end": int(ent.get("end", 0)),
                    "metadata": ent.get("metadata", {}),
                }
                entities.append(entity)

        except (json.JSONDecodeError, KeyError, ValueError, AttributeError) as exc:
            # 解析失败时返回空结果
            pass

        return {
            "entities": entities,
            "text": text,
            "model": self._model,
            "raw_response": str(raw),
        }

    # ---- PHI 检测 ----

    def detect_phi(
        self,
        text: str,
        *,
        system_prompt: Optional[str] = None,
        use_pattern_precheck: bool = True,
        **kwargs,
    ) -> "PHIDetectionResult":
        """检测医疗文本中的受保护健康信息 (PHI)。

        同时使用正则规则快速扫描和 GLM 模型深度检测，
        合并结果以获得最佳覆盖。

        Args:
            text: 输入文本
            system_prompt: 自定义检测 prompt
            use_pattern_precheck: 是否先使用正则规则预检
            **kwargs: 额外参数

        Returns:
            PHIDetectionResult 对象
        """
        from medilens.core.phi import (
            PHIDetectionResult,
            PHIEntity,
            PHICategory,
            detect_phi_by_pattern,
            merge_phi_results,
        )

        # 1. 正则规则预检
        pattern_entities: list[PHIEntity] = []
        if use_pattern_precheck:
            pattern_entities = detect_phi_by_pattern(text)

        # 2. GLM 模型深度检测
        prompt = system_prompt or PHI_SYSTEM_PROMPT
        model_entities: list[PHIEntity] = []

        try:
            raw = self._call_glm(
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": f"请检测以下医疗文本中的敏感信息：\n\n{text}"},
                ],
                response_format={"type": "json_object"},
                **kwargs,
            )

            model_entities = self._parse_phi_response(raw)

        except GLMClientError:
            # 模型检测失败时，仅使用规则检测结果
            pass

        # 3. 合并结果
        merged = merge_phi_results(pattern_entities, model_entities)

        return PHIDetectionResult(
            entities=merged,
            text=text,
            model=self._model,
            raw_response=str(raw) if model_entities else None,
        )

    def _parse_phi_response(self, raw: Any) -> List:
        """解析 GLM API 返回中的 PHI 实体。"""
        from medilens.core.phi import PHIEntity, PHICategory

        phi_entities: list[PHIEntity] = []

        try:
            content = raw
            if isinstance(raw, dict):
                if "choices" in raw:
                    content = raw["choices"][0]["message"]["content"]
                elif "content" in raw:
                    content = raw["content"]

            if isinstance(content, str):
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()
                data = json.loads(content)
            elif isinstance(content, dict):
                data = content
            else:
                return phi_entities

            for ent in data.get("entities", []):
                phi_entities.append(PHIEntity(
                    text=ent.get("text", ""),
                    category=PHICategory(ent.get("category", "OTHER")),
                    confidence=float(ent.get("confidence", 1.0)),
                    start=int(ent.get("start", 0)),
                    end=int(ent.get("end", 0)),
                    metadata=ent.get("metadata", {}),
                ))

        except (json.JSONDecodeError, KeyError, ValueError, AttributeError):
            pass

        return phi_entities

    # ---- 文本分类（委托给 classifier） ----

    def classify_text(
        self,
        text: str,
        **kwargs,
    ) -> Dict[str, Any]:
        """对医疗文本进行分类（兼容性接口）。

        Args:
            text: 输入文本
            **kwargs: 额外参数

        Returns:
            分类结果的字典表示
        """
        from medilens.core.classifier import MedicalTextClassifier

        classifier = MedicalTextClassifier(self)
        result = classifier.classify(text, **kwargs)
        return result.to_dict()
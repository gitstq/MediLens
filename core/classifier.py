"""
医镜 (MediLens) - 医疗文本分类器

提供基于 GLM-5.1 的中文医疗文本分类功能，
支持科室分类、严重程度评估和专科细分。
"""

from __future__ import annotations

import enum
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


class MedicalCategory(str, enum.Enum):
    """医疗科室/领域分类枚举。"""

    # ---- 内科相关 ----
    INTERNAL_MEDICINE = "INTERNAL_MEDICINE"
    """内科"""

    CARDIOVASCULAR = "CARDIOVASCULAR"
    """心血管内科"""

    RESPIRATORY = "RESPIRATORY"
    """呼吸内科"""

    DIGESTIVE = "DIGESTIVE"
    """消化内科"""

    ENDOCRINOLOGY = "ENDOCRINOLOGY"
    """内分泌科"""

    NEPHROLOGY = "NEPHROLOGY"
    """肾内科"""

    NEUROLOGY = "NEUROLOGY"
    """神经内科"""

    HEMATOLOGY = "HEMATOLOGY"
    """血液科"""

    # ---- 外科相关 ----
    SURGERY = "SURGERY"
    """外科"""

    ORTHOPEDICS = "ORTHOPEDICS"
    """骨科 / 矫形外科"""

    CARDIAC_SURGERY = "CARDIAC_SURGERY"
    """心脏外科"""

    NEUROSURGERY = "NEUROSURGERY"
    """神经外科"""

    UROLOGY = "UROLOGY"
    """泌尿外科"""

    # ---- 妇儿相关 ----
    GYNECOLOGY = "GYNECOLOGY"
    """妇科"""

    OBSTETRICS = "OBSTETRICS"
    """产科"""

    PEDIATRICS = "PEDIATRICS"
    """儿科"""

    NEONATOLOGY = "NEONATOLOGY"
    """新生儿科"""

    # ---- 五官与皮肤 ----
    OPHTHALMOLOGY = "OPHTHALMOLOGY"
    """眼科"""

    OTORHINOLARYNGOLOGY = "OTORHINOLARYNGOLOGY"
    """耳鼻喉科"""

    STOMATOLOGY = "STOMATOLOGY"
    """口腔科"""

    DERMATOLOGY = "DERMATOLOGY"
    """皮肤科"""

    # ---- 肿瘤与重症 ----
    ONCOLOGY = "ONCOLOGY"
    """肿瘤科"""

    ICU = "ICU"
    """重症医学科"""

    EMERGENCY = "EMERGENCY"
    """急诊科"""

    # ---- 中医及其他 ----
    TCM = "TCM"
    """中医科"""

    REHABILITATION = "REHABILITATION"
    """康复科"""

    PSYCHIATRY = "PSYCHIATRY"
    """精神科 / 心理科"""

    INFECTIOUS = "INFECTIOUS"
    """感染科"""

    IMAGING = "IMAGING"
    """医学影像科"""

    LABORATORY = "LABORATORY"
    """检验科"""

    GENERAL = "GENERAL"
    """全科 / 未明确分类"""

    OTHER = "OTHER"
    """其他"""


class SeverityLevel(str, enum.Enum):
    """医疗严重程度等级。"""

    EMERGENCY = "EMERGENCY"
    """急诊/危重：需要立即医疗干预，如急性心肌梗死、严重外伤"""

    URGENT = "URGENT"
    """紧急/ urgent：需要尽快处理，但不会立即危及生命，如高热、剧烈腹痛"""

    ROUTINE = "ROUTINE"
    """常规/门诊：常规诊疗、慢性病复诊"""

    ELECTIVE = "ELECTIVE"
    """择期/非紧急：可预约安排的诊疗、体检"""


@dataclass
class ClassificationResult:
    """医疗文本分类结果。

    Attributes:
        category: 主要科室/领域分类
        confidence: 分类置信度 (0.0 ~ 1.0)
        reasoning: 分类推理过程说明
        sub_category: 细分专科（可选）
        severity: 严重程度评估
        keywords: 与分类相关的关键词
        model: 使用的模型
    """

    category: MedicalCategory = MedicalCategory.OTHER
    """主要科室/领域分类"""

    confidence: float = 0.0
    """分类置信度 (0.0 ~ 1.0)"""

    reasoning: str = ""
    """分类推理过程说明"""

    sub_category: Optional[str] = None
    """细分专科（可选），如 ''高血压''、''2型糖尿病''"""

    severity: SeverityLevel = SeverityLevel.ROUTINE
    """严重程度评估"""

    keywords: List[str] = field(default_factory=list)
    """与分类相关的关键词"""

    model: str = ""
    """使用的模型"""

    raw_response: Optional[str] = None
    """API 原始返回"""

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典。"""
        return {
            "category": self.category.value,
            "category_label": self._get_category_label(),
            "confidence": self.confidence,
            "reasoning": self.reasoning,
            "sub_category": self.sub_category,
            "severity": self.severity.value,
            "severity_label": self._get_severity_label(),
            "keywords": self.keywords,
            "model": self.model,
        }

    def _get_category_label(self) -> str:
        """获取分类的中文标签。"""
        labels: Dict[MedicalCategory, str] = {
            MedicalCategory.INTERNAL_MEDICINE: "内科",
            MedicalCategory.CARDIOVASCULAR: "心血管内科",
            MedicalCategory.RESPIRATORY: "呼吸内科",
            MedicalCategory.DIGESTIVE: "消化内科",
            MedicalCategory.ENDOCRINOLOGY: "内分泌科",
            MedicalCategory.NEPHROLOGY: "肾内科",
            MedicalCategory.NEUROLOGY: "神经内科",
            MedicalCategory.HEMATOLOGY: "血液科",
            MedicalCategory.SURGERY: "外科",
            MedicalCategory.ORTHOPEDICS: "骨科",
            MedicalCategory.CARDIAC_SURGERY: "心脏外科",
            MedicalCategory.NEUROSURGERY: "神经外科",
            MedicalCategory.UROLOGY: "泌尿外科",
            MedicalCategory.GYNECOLOGY: "妇科",
            MedicalCategory.OBSTETRICS: "产科",
            MedicalCategory.PEDIATRICS: "儿科",
            MedicalCategory.NEONATOLOGY: "新生儿科",
            MedicalCategory.OPHTHALMOLOGY: "眼科",
            MedicalCategory.OTORHINOLARYNGOLOGY: "耳鼻喉科",
            MedicalCategory.STOMATOLOGY: "口腔科",
            MedicalCategory.DERMATOLOGY: "皮肤科",
            MedicalCategory.ONCOLOGY: "肿瘤科",
            MedicalCategory.ICU: "重症医学科",
            MedicalCategory.EMERGENCY: "急诊科",
            MedicalCategory.TCM: "中医科",
            MedicalCategory.REHABILITATION: "康复科",
            MedicalCategory.PSYCHIATRY: "精神科",
            MedicalCategory.INFECTIOUS: "感染科",
            MedicalCategory.IMAGING: "医学影像科",
            MedicalCategory.LABORATORY: "检验科",
            MedicalCategory.GENERAL: "全科",
            MedicalCategory.OTHER: "其他",
        }
        return labels.get(self.category, "未知")

    def _get_severity_label(self) -> str:
        """获取严重程度中文标签。"""
        labels = {
            SeverityLevel.EMERGENCY: "急诊/危重",
            SeverityLevel.URGENT: "紧急",
            SeverityLevel.ROUTINE: "常规",
            SeverityLevel.ELECTIVE: "择期",
        }
        return labels.get(self.severity, "未知")


@dataclass
class BatchClassificationResult:
    """批量分类结果。"""

    results: List[ClassificationResult] = field(default_factory=list)
    """分类结果列表"""

    total: int = 0
    """总数"""

    success: int = 0
    """成功数"""

    failed: int = 0
    """失败数"""

    model: str = ""
    """使用的模型"""

    def summary(self) -> Dict[str, Any]:
        """生成统计摘要。"""
        category_counts: Dict[str, int] = {}
        severity_counts: Dict[str, int] = {}

        for r in self.results:
            cat_key = r.category.value
            category_counts[cat_key] = category_counts.get(cat_key, 0) + 1
            sev_key = r.severity.value
            severity_counts[sev_key] = severity_counts.get(sev_key, 0) + 1

        return {
            "total": self.total,
            "success": self.success,
            "failed": self.failed,
            "success_rate": round(self.success / self.total * 100, 2) if self.total > 0 else 0,
            "category_distribution": category_counts,
            "severity_distribution": severity_counts,
            "model": self.model,
        }


# ---- Classifier system prompts ----

CLASSIFIER_SYSTEM_PROMPT = """你是一位资深的中文医疗文本分类专家。你的任务是对输入的医疗文本进行精确分类。

请分析以下方面：
1. **主要科室分类**：判断文本应归属的临床科室
2. **细分专科**：更具体的亚专科方向
3. **严重程度**：评估病情紧急程度
4. **关键线索**：提取支持分类判断的关键词

请以 JSON 格式输出，格式如下：
```json
{
  "category": "科室枚举值",
  "confidence": 0.95,
  "reasoning": "分类推理过程",
  "sub_category": "细分专科名称或 null",
  "severity": "严重程度枚举值",
  "keywords": ["关键词1", "关键词2"]
}
```

可用的科室枚举值：INTERNAL_MEDICINE, CARDIOVASCULAR, RESPIRATORY, DIGESTIVE, ENDOCRINOLOGY, NEPHROLOGY, NEUROLOGY, HEMATOLOGY, SURGERY, ORTHOPEDICS, CARDIAC_SURGERY, NEUROSURGERY, UROLOGY, GYNECOLOGY, OBSTETRICS, PEDIATRICS, NEONATOLOGY, OPHTHALMOLOGY, OTORHINOLARYNGOLOGY, STOMATOLOGY, DERMATOLOGY, ONCOLOGY, ICU, EMERGENCY, TCM, REHABILITATION, PSYCHIATRY, INFECTIOUS, IMAGING, LABORATORY, GENERAL, OTHER

可用的严重程度枚举值：EMERGENCY(危重/需立即干预), URGENT(紧急/需尽快处理), ROUTINE(常规/门诊), ELECTIVE(择期/非紧急)

请确保 confidence 介于 0.0 和 1.0 之间。"""


class MedicalTextClassifier:
    """医疗文本分类器。

    使用 GLM-5.1 模型对中文医疗文本进行科室分类、严重程度评估。

    Args:
        client: GLMClient 实例
    """

    def __init__(self, client) -> None:
        self._client = client

    def classify(
        self,
        text: str,
        *,
        system_prompt: Optional[str] = None,
        **kwargs,
    ) -> ClassificationResult:
        """对单条医疗文本进行分类。

        Args:
            text: 输入的中文医疗文本
            system_prompt: 可覆盖默认的 system prompt
            **kwargs: 透传给 GLMClient 的额外参数

        Returns:
            分类结果

        Examples:
            >>> classifier.classify("患者突发胸痛伴大汗半小时")
            ClassificationResult(category=CARDIOVASCULAR, severity=EMERGENCY, ...)
        """
        prompt = system_prompt or CLASSIFIER_SYSTEM_PROMPT

        raw = self._client._call_glm(
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": f"请分类以下医疗文本：\n\n{text}"},
            ],
            response_format={"type": "json_object"},
            **kwargs,
        )

        return self._parse_response(raw, text)

    def _parse_response(self, raw_response: Any, text: str) -> ClassificationResult:
        """解析 GLM API 返回，构造 ClassificationResult。"""
        result = ClassificationResult(model=self._client.model, raw_response=str(raw_response))

        try:
            content = raw_response
            if hasattr(raw_response, "choices"):
                content = raw_response.choices[0].message.content
            elif isinstance(raw_response, dict):
                if "choices" in raw_response:
                    content = raw_response["choices"][0]["message"]["content"]
                elif "content" in raw_response:
                    content = raw_response["content"]

            if isinstance(content, str):
                # 尝试从 markdown 代码块中提取 JSON
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()

                data = json.loads(content)
            elif isinstance(content, dict):
                data = content
            else:
                msg = f"无法解析模型返回: {type(raw_response)}"
                raise ValueError(msg)

            category_str = data.get("category", "OTHER")
            severity_str = data.get("severity", "ROUTINE")

            result.category = MedicalCategory(category_str) if category_str in MedicalCategory._value2member_map_ else MedicalCategory.OTHER
            result.confidence = float(data.get("confidence", 0.0))
            result.reasoning = str(data.get("reasoning", ""))
            result.sub_category = data.get("sub_category") or None
            result.keywords = data.get("keywords", [])

            if severity_str in SeverityLevel._value2member_map_:
                result.severity = SeverityLevel(severity_str)

        except (json.JSONDecodeError, KeyError, ValueError, AttributeError) as exc:
            result.reasoning = f"解析返回结果时出错: {exc}"
            result.confidence = 0.0

        return result

    def classify_batch(
        self,
        texts: List[str],
        *,
        max_concurrency: int = 5,
        **kwargs,
    ) -> BatchClassificationResult:
        """批量分类多条医疗文本。

        Args:
            texts: 文本列表
            max_concurrency: 最大并发数
            **kwargs: 透传给 classify 的参数

        Returns:
            批量分类结果
        """
        import asyncio

        async def _run_batch() -> BatchClassificationResult:
            sem = asyncio.Semaphore(max_concurrency)

            async def _classify_one(text: str) -> ClassificationResult:
                async with sem:
                    # 暂用同步方式（GLMClient 可扩展异步支持）
                    return self.classify(text, **kwargs)

            tasks = [_classify_one(t) for t in texts]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            batch_result = BatchClassificationResult(
                total=len(texts),
                model=self._client.model,
            )

            for r in results:
                if isinstance(r, ClassificationResult):
                    batch_result.results.append(r)
                    batch_result.success += 1
                else:
                    batch_result.results.append(ClassificationResult())
                    batch_result.failed += 1

            return batch_result

        return asyncio.run(_run_batch())

    def assess_severity(self, text: str, **kwargs) -> SeverityLevel:
        """仅评估文本的严重程度。

        Args:
            text: 输入文本
            **kwargs: 额外参数

        Returns:
            严重程度等级
        """
        result = self.classify(text, **kwargs)
        return result.severity
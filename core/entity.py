"""
医镜 (MediLens) - 医疗实体提取结果模型

定义医疗领域命名实体识别的数据结构，支持中文医疗实体类型。
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


class EntityType(str, enum.Enum):
    """医疗实体类型枚举，覆盖中文医疗领域主要实体类别。"""

    # 疾病与诊断
    DISEASE = "DISEASE"
    """疾病名称，如：糖尿病、高血压、新型冠状病毒肺炎"""

    # 临床症状
    SYMPTOM = "SYMPTOM"
    """临床症状，如：发热、咳嗽、腹痛、头痛"""

    # 药物
    DRUG = "DRUG"
    """药物名称，如：阿莫西林、二甲双胍、布洛芬"""

    # 检查检验
    EXAMINATION = "EXAMINATION"
    """检查项目，如：血常规、CT、心电图、胃镜"""

    # 治疗方案
    TREATMENT = "TREATMENT"
    """治疗方案，如：化疗、手术切除、物理治疗"""

    # 解剖部位
    ANATOMY = "ANATOMY"
    """解剖部位，如：肺部、心脏、肝脏、左膝关节"""

    # 手术操作
    PROCEDURE = "PROCEDURE"
    """手术操作，如：阑尾切除术、冠状动脉搭桥术"""

    # 医学度量
    MEASUREMENT = "MEASUREMENT"
    """医学度量值，如：38.5℃、120/80mmHg、7.8mmol/L"""

    # 科室
    DEPARTMENT = "DEPARTMENT"
    """科室名称，如：内科、外科、儿科、妇产科"""

    # 疾病阶段
    DISEASE_STAGE = "DISEASE_STAGE"
    """疾病分期/阶段，如：I期、晚期、急性期"""

    # 过敏原
    ALLERGEN = "ALLERGEN"
    """过敏原，如：青霉素、花粉、海鲜"""

    # 家族病史
    FAMILY_HISTORY = "FAMILY_HISTORY"
    """家族病史描述"""

    # 疫苗
    VACCINE = "VACCINE"
    """疫苗名称，如：新冠疫苗、流感疫苗、HPV疫苗"""

    # 医疗设备
    MEDICAL_DEVICE = "MEDICAL_DEVICE"
    """医疗设备，如：呼吸机、心脏起搏器、胰岛素泵"""

    # 检验指标
    LAB_INDICATOR = "LAB_INDICATOR"
    """检验指标名称，如：白细胞计数、血糖、转氨酶"""

    # 中医术语
    TCM_TERM = "TCM_TERM"
    """中医术语，如：气血两虚、阴阳失调、风寒袭肺"""

    # 通用 - 无法分类时使用
    OTHER = "OTHER"
    """其他未分类医疗实体"""


@dataclass(frozen=True)
class MedicalEntity:
    """医疗实体，表示从文本中识别出的一个医学相关实体。

    Attributes:
        text: 实体原文
        label: 实体类型
        confidence: 置信度 (0.0 ~ 1.0)
        start: 实体在原文中的起始字符索引（含）
        end: 实体在原文中的结束字符索引（不含）
        metadata: 附加元数据
    """

    text: str
    """实体原文"""

    label: EntityType
    """实体类型"""

    confidence: float = 1.0
    """置信度 (0.0 ~ 1.0)"""

    start: int = 0
    """实体在原文中的起始字符索引（含）"""

    end: int = 0
    """实体在原文中的结束字符索引（不含）"""

    metadata: Dict[str, Any] = field(default_factory=dict)
    """附加元数据，如标准术语映射、ICD编码等"""

    def __post_init__(self) -> None:
        """冻结数据类的后初始化验证。"""
        if not 0.0 <= self.confidence <= 1.0:
            msg = f"confidence 必须在 [0.0, 1.0] 范围内，当前值为 {self.confidence}"
            raise ValueError(msg)
        if self.start < 0:
            msg = f"start 不能为负数，当前值为 {self.start}"
            raise ValueError(msg)
        if self.end < self.start:
            msg = f"end ({self.end}) 不能小于 start ({self.start})"
            raise ValueError(msg)
        if len(self.text) != self.end - self.start and not (self.start == 0 and self.end == 0):
            msg = (
                f"文本长度 ({len(self.text)}) 与索引区间 "
                f"[{self.start}, {self.end}) 不匹配"
            )
            raise ValueError(msg)

    def to_dict(self) -> Dict[str, Any]:
        """将实体转换为字典。"""
        return {
            "text": self.text,
            "label": self.label.value,
            "confidence": self.confidence,
            "start": self.start,
            "end": self.end,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> MedicalEntity:
        """从字典创建实体。"""
        return cls(
            text=data["text"],
            label=EntityType(data["label"]),
            confidence=data.get("confidence", 1.0),
            start=data.get("start", 0),
            end=data.get("end", 0),
            metadata=data.get("metadata", {}),
        )


@dataclass
class EntityExtractionResult:
    """实体提取结果，包含从文本中提取的所有医疗实体及相关信息。

    Attributes:
        entities: 提取到的实体列表
        text: 原始输入文本
        model: 使用的模型名称
        raw_response: GLM API 原始返回内容
    """

    entities: List[MedicalEntity] = field(default_factory=list)
    """提取到的实体列表"""

    text: str = ""
    """原始输入文本"""

    model: str = ""
    """使用的模型名称"""

    raw_response: Optional[str] = None
    """GLM API 原始返回内容"""

    def to_dict(self) -> Dict[str, Any]:
        """将提取结果转换为字典。"""
        return {
            "entities": [e.to_dict() for e in self.entities],
            "text": self.text,
            "model": self.model,
            "entity_count": len(self.entities),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> EntityExtractionResult:
        """从字典创建提取结果。"""
        return cls(
            entities=[MedicalEntity.from_dict(e) for e in data.get("entities", [])],
            text=data.get("text", ""),
            model=data.get("model", ""),
            raw_response=data.get("raw_response"),
        )

    def get_entities_by_type(self, entity_type: EntityType) -> List[MedicalEntity]:
        """按实体类型过滤。

        Args:
            entity_type: 要过滤的实体类型

        Returns:
            匹配该类型的实体列表
        """
        return [e for e in self.entities if e.label == entity_type]

    def get_entities_by_confidence(self, min_confidence: float = 0.5) -> List[MedicalEntity]:
        """按置信度阈值过滤。

        Args:
            min_confidence: 最低置信度阈值

        Returns:
            置信度不低于阈值的实体列表
        """
        return [e for e in self.entities if e.confidence >= min_confidence]

    def summary(self) -> Dict[str, int]:
        """返回实体类型的统计摘要。

        Returns:
            各实体类型及其数量的映射
        """
        counts: Dict[str, int] = {}
        for entity in self.entities:
            key = entity.label.value
            counts[key] = counts.get(key, 0) + 1
        return counts

    def __len__(self) -> int:
        return len(self.entities)
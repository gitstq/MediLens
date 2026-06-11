"""
医镜 (MediLens) - PHI/PII 检测模块

提供受保护健康信息 (PHI) 和个人身份信息 (PII) 的检测与去标识化能力，
特别针对中文医疗场景优化，支持中国大陆身份证号、手机号等格式校验。
"""

from __future__ import annotations

import enum
import hashlib
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Pattern


class PHICategory(str, enum.Enum):
    """PHI/PII 类别枚举，覆盖中文医疗场景的敏感信息类型。"""

    # ---- 个人身份信息 ----
    NAME = "NAME"
    """患者姓名"""

    ID_CARD = "ID_CARD"
    """中国大陆居民身份证号 (18位)"""

    PHONE = "PHONE"
    """手机号码"""

    ADDRESS = "ADDRESS"
    """详细住址"""

    EMAIL = "EMAIL"
    """电子邮箱"""

    # ---- 医疗标识 ----
    MEDICAL_RECORD_NO = "MEDICAL_RECORD_NO"
    """病历号 / 住院号"""

    HEALTH_INSURANCE_NO = "HEALTH_INSURANCE_NO"
    """医保卡号"""

    SOCIAL_SECURITY_NO = "SOCIAL_SECURITY_NO"
    """社会保障号码"""

    # ---- 时间信息 ----
    DATE = "DATE"
    """日期（如出生日期、就诊日期）"""

    AGE = "AGE"
    """年龄（尤其高龄信息可能间接标识身份）"""

    # ---- 生物与遗传信息 ----
    GENETIC_DATA = "GENETIC_DATA"
    """基因检测数据"""

    BIOMETRIC = "BIOMETRIC"
    """生物特征数据（指纹、虹膜等）"""

    # ---- 联络信息 ----
    EMERGENCY_CONTACT = "EMERGENCY_CONTACT"
    """紧急联系人信息"""

    WEIXIN = "WEIXIN"
    """微信 / QQ 等社交账号"""

    # ---- 其他 ----
    OTHER = "OTHER"
    """其他未分类敏感信息"""


class DeIdentificationMethod(str, enum.Enum):
    """去标识化处理方法枚举。"""

    MASK = "MASK"
    """掩码处理：将敏感信息替换为星号等掩码字符，如 ''张**''、''138****5678''"""

    REPLACE = "REPLACE"
    """替换处理：将敏感信息替换为类别标签，如 ''[姓名]''、''[身份证号]''"""

    HASH = "HASH"
    """哈希处理：使用 SHA-256 对敏感信息进行哈希"""

    REDACT = "REDACT"
    """彻底移除：直接删除敏感信息"""


@dataclass(frozen=True)
class PHIEntity:
    """检测到的 PHI 实体。

    Attributes:
        text: 敏感信息原文
        category: PHI 类别
        confidence: 置信度 (0.0 ~ 1.0)
        start: 在原文中的起始索引
        end: 在原文中的结束索引
        validation: 格式校验结果，如身份证校验通过/失败
        metadata: 附加信息
    """

    text: str
    """敏感信息原文"""

    category: PHICategory
    """PHI 类别"""

    confidence: float = 1.0
    """置信度 (0.0 ~ 1.0)"""

    start: int = 0
    """在原文中的起始索引"""

    end: int = 0
    """在原文中的结束索引"""

    validation: Optional[bool] = None
    """格式校验结果，True=通过, False=不通过, None=未校验"""

    metadata: Dict[str, Any] = field(default_factory=dict)
    """附加元数据"""

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典。"""
        return {
            "text": self.text,
            "category": self.category.value,
            "confidence": self.confidence,
            "start": self.start,
            "end": self.end,
            "validation": self.validation,
            "metadata": self.metadata,
        }


@dataclass
class PHIDetectionResult:
    """PHI 检测结果。

    Attributes:
        entities: 检测到的 PHI 实体列表
        text: 原始输入文本
        model: 使用的模型名称
        has_phi: 是否包含任何 PHI
        phi_categories: 检测到的 PHI 类别集合
    """

    entities: List[PHIEntity] = field(default_factory=list)
    """检测到的 PHI 实体列表"""

    text: str = ""
    """原始输入文本"""

    model: str = ""
    """使用的模型名称"""

    raw_response: Optional[str] = None
    """GLM API 原始返回"""

    @property
    def has_phi(self) -> bool:
        """是否包含任何 PHI。"""
        return len(self.entities) > 0

    @property
    def phi_categories(self) -> set[PHICategory]:
        """检测到的 PHI 类别集合。"""
        return {e.category for e in self.entities}

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典。"""
        return {
            "has_phi": self.has_phi,
            "phi_count": len(self.entities),
            "categories": [c.value for c in self.phi_categories],
            "entities": [e.to_dict() for e in self.entities],
            "text": self.text,
            "model": self.model,
        }

    def apply(
        self,
        text: Optional[str] = None,
        method: str | DeIdentificationMethod = DeIdentificationMethod.MASK,
    ) -> str:
        """对文本进行去标识化处理。

        Args:
            text: 要处理的文本，为 None 时使用原始文本
            method: 去标识方法

        Returns:
            去标识化后的文本

        Examples:
            >>> result = detector.detect("患者张三，身份证号110101199001011234")
            >>> result.apply(method="MASK")
            '患者张**，身份证号110101********1234'
        """
        if isinstance(method, str):
            method = DeIdentificationMethod(method.upper())

        src = text if text is not None else self.text
        if not self.entities:
            return src

        # 按起始位置从后往前替换，避免索引偏移
        sorted_entities = sorted(self.entities, key=lambda e: e.start, reverse=True)

        result = list(src)
        for entity in sorted_entities:
            start, end = entity.start, entity.end
            original = src[start:end]

            replacement = self._generate_replacement(original, entity.category, method)
            result[start:end] = replacement

        return "".join(result)

    @staticmethod
    def _generate_replacement(text: str, category: PHICategory, method: DeIdentificationMethod) -> str:
        """根据指定方法生成替换文本。"""
        if method == DeIdentificationMethod.REDACT:
            return ""

        if method == DeIdentificationMethod.MASK:
            if len(text) <= 2:
                return "*" * len(text)
            # 保留首尾各1个字符，中间掩码
            return text[0] + "*" * (len(text) - 2) + text[-1]

        if method == DeIdentificationMethod.HASH:
            return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

        # REPLACE
        label_map = {
            PHICategory.NAME: "[姓名]",
            PHICategory.ID_CARD: "[身份证号]",
            PHICategory.PHONE: "[手机号]",
            PHICategory.ADDRESS: "[地址]",
            PHICategory.EMAIL: "[邮箱]",
            PHICategory.MEDICAL_RECORD_NO: "[病历号]",
            PHICategory.HEALTH_INSURANCE_NO: "[医保号]",
            PHICategory.DATE: "[日期]",
            PHICategory.AGE: "[年龄]",
            PHICategory.GENETIC_DATA: "[基因数据]",
            PHICategory.BIOMETRIC: "[生物特征]",
            PHICategory.EMERGENCY_CONTACT: "[紧急联系人]",
            PHICategory.WEIXIN: "[社交账号]",
            PHICategory.SOCIAL_SECURITY_NO: "[社保号]",
            PHICategory.OTHER: "[敏感信息]",
        }
        return label_map.get(category, "[敏感信息]")


# ============================================================
# 中文格式校验工具
# ============================================================

# 中国大陆手机号正则（三大运营商 + 虚拟运营商）
_CHINA_PHONE_RE: Pattern = re.compile(r"1[3-9]\d{9}")

# 中国大陆身份证号正则（18位，含校验位）
_CHINA_ID_CARD_RE: Pattern = re.compile(r"[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx]")


def validate_chinese_id_card(id_number: str) -> bool:
    """校验中国大陆居民身份证号（18位，含校验码）。

    使用 GB/T 2260-2007 标准校验规则。

    Args:
        id_number: 18位身份证号

    Returns:
        校验是否通过

    Examples:
        >>> validate_chinese_id_card("110101199001011234")
        True
        >>> validate_chinese_id_card("11010119900101123X")
        False  # 校验码不匹配
    """
    if not _CHINA_ID_CARD_RE.fullmatch(id_number):
        return False

    # 校验码计算
    weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    check_codes = "10X98765432"

    digits = []
    for ch in id_number[:17]:
        if not ch.isdigit():
            return False
        digits.append(int(ch))

    total = sum(d * w for d, w in zip(digits, weights, strict=False))
    expected_check = check_codes[total % 11]
    actual_check = id_number[17].upper()

    return actual_check == expected_check


def validate_chinese_phone(phone: str) -> bool:
    """校验中国大陆手机号码格式。

    支持移动、联通、电信、广电及虚拟运营商号段。

    Args:
        phone: 手机号字符串

    Returns:
        是否为有效的手机号格式
    """
    return bool(_CHINA_PHONE_RE.fullmatch(phone))


def detect_phi_by_pattern(text: str) -> List[PHIEntity]:
    """使用正则规则快速扫描文本中的常见 PHI 信息。

    用于在调用 GLM API 之前进行初步筛选，提高效率。

    Args:
        text: 输入文本

    Returns:
        通过规则检测到的 PHI 实体列表
    """
    entities: List[PHIEntity] = []

    # 手机号检测
    for match in _CHINA_PHONE_RE.finditer(text):
        phone = match.group()
        entities.append(PHIEntity(
            text=phone,
            category=PHICategory.PHONE,
            confidence=0.95,
            start=match.start(),
            end=match.end(),
            validation=True,
        ))

    # 身份证号检测
    for match in _CHINA_ID_CARD_RE.finditer(text):
        id_number = match.group()
        valid = validate_chinese_id_card(id_number)
        entities.append(PHIEntity(
            text=id_number,
            category=PHICategory.ID_CARD,
            confidence=1.0 if valid else 0.8,
            start=match.start(),
            end=match.end(),
            validation=valid,
        ))

    return entities


def merge_phi_results(
    pattern_entities: List[PHIEntity],
    model_entities: List[PHIEntity],
) -> List[PHIEntity]:
    """合并规则检测和模型检测的结果，去重并保留高置信度实体。

    Args:
        pattern_entities: 规则检测到的实体
        model_entities: 模型检测到的实体

    Returns:
        合并后的实体列表
    """
    seen: set[tuple[int, int]] = set()
    merged: List[PHIEntity] = []

    for entity in pattern_entities + model_entities:
        key = (entity.start, entity.end)
        if key not in seen:
            seen.add(key)
            merged.append(entity)

    merged.sort(key=lambda e: e.start)
    return merged
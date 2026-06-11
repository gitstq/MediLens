"""
医镜 (MediLens) - 核心模块

导出所有核心分析组件，包括分析引擎、实体模型、PHI 检测、文本分类和批量处理。
"""

from __future__ import annotations

from medilens.core.analyzer import (
    GLMClient,
    GLMClientAuthError,
    GLMClientError,
    GLMClientRateLimitError,
    GLMClientTimeoutError,
)
from medilens.core.batch import (
    BatchProcessingError,
    BatchProcessor,
    BatchResult,
    BatchSummary,
    create_batch_processor,
)
from medilens.core.classifier import (
    BatchClassificationResult,
    ClassificationResult,
    MedicalCategory,
    MedicalTextClassifier,
    SeverityLevel,
)
from medilens.core.entity import (
    EntityExtractionResult,
    EntityType,
    MedicalEntity,
)
from medilens.core.phi import (
    DeIdentificationMethod,
    PHICategory,
    PHIDetectionResult,
    PHIEntity,
    detect_phi_by_pattern,
    merge_phi_results,
    validate_chinese_id_card,
    validate_chinese_phone,
)

__all__ = [
    # 分析引擎
    "GLMClient",
    "GLMClientError",
    "GLMClientAuthError",
    "GLMClientRateLimitError",
    "GLMClientTimeoutError",
    # 实体提取
    "MedicalEntity",
    "EntityExtractionResult",
    "EntityType",
    # PHI 检测
    "PHIEntity",
    "PHIDetectionResult",
    "PHICategory",
    "DeIdentificationMethod",
    "detect_phi_by_pattern",
    "merge_phi_results",
    "validate_chinese_id_card",
    "validate_chinese_phone",
    # 文本分类
    "MedicalCategory",
    "SeverityLevel",
    "ClassificationResult",
    "BatchClassificationResult",
    "MedicalTextClassifier",
    # 批量处理
    "BatchProcessor",
    "BatchResult",
    "BatchSummary",
    "BatchProcessingError",
    "create_batch_processor",
]
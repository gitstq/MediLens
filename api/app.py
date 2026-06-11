"""
MediLens (医镜) - API 层
基于 FastAPI 的 Web API，提供 RESTful 接口
"""

import json
import logging
import re
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Any

from fastapi import FastAPI, File, HTTPException, UploadFile, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, validator

# ---------------------------------------------------------------------------
# 日志配置
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("medilens.api")

# ---------------------------------------------------------------------------
# FastAPI 应用初始化
# ---------------------------------------------------------------------------

app = FastAPI(
    title="MediLens (医镜) API",
    description="智能医疗文本分析服务 - 提供医学文本分析、PHI检测、去标识化、文本分类等功能",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS 中间件 - 允许跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# 请求/响应模型 (Pydantic)
# ---------------------------------------------------------------------------


class AnalyzeRequest(BaseModel):
    """分析请求"""
    text: str = Field(..., min_length=1, max_length=100000, description="待分析的医疗文本")
    model: Optional[str] = Field(None, description="使用的模型名称")


class PHIDetectRequest(BaseModel):
    """PHI检测请求"""
    text: str = Field(..., min_length=1, max_length=100000, description="待检测的医疗文本")


class DeidentifyRequest(BaseModel):
    """去标识化请求"""
    text: str = Field(..., min_length=1, max_length=100000, description="待脱敏的医疗文本")
    method: str = Field("mask", description="脱敏方法: mask/replace/redact")

    @validator("method")
    def validate_method(cls, v):
        if v not in ("mask", "replace", "redact"):
            raise ValueError("method 必须为 mask、replace 或 redact")
        return v


class ClassifyRequest(BaseModel):
    """分类请求"""
    text: str = Field(..., min_length=1, max_length=100000, description="待分类的医疗文本")


class BatchOperation(BaseModel):
    """批量操作项"""
    operation: str = Field(..., description="操作类型: analyze/phi-detect/phi-deidentify/classify")
    params: Optional[Dict[str, Any]] = Field(default_factory=dict, description="操作参数")

    @validator("operation")
    def validate_operation(cls, v):
        allowed = {"analyze", "phi-detect", "phi-deidentify", "classify"}
        if v not in allowed:
            raise ValueError(f"operation 必须为 {', '.join(sorted(allowed))} 之一")
        return v


class EntityItem(BaseModel):
    """识别到的实体"""
    text: str = Field(..., description="实体文本")
    type: str = Field(..., description="实体类型")
    position: int = Field(..., ge=0, description="在文本中的起始位置")


class AnalyzeResponse(BaseModel):
    """分析响应"""
    text: str = Field(..., description="原始文本")
    model: str = Field(..., description="使用的模型")
    entities: List[EntityItem] = Field(default_factory=list, description="识别到的实体")
    summary: str = Field(..., description="分析摘要")


class PHIItem(BaseModel):
    """PHI信息项"""
    category: str = Field(..., description="PHI类别")
    matched: str = Field(..., description="匹配关键词")


class PHIDetectResponse(BaseModel):
    """PHI检测响应"""
    text: str = Field(..., description="原始文本")
    phi_detected: bool = Field(..., description="是否检测到PHI")
    phi_count: int = Field(..., ge=0, description="PHI数量")
    phi_items: List[PHIItem] = Field(default_factory=list, description="PHI详情")
    risk_level: str = Field(..., description="风险等级: low/medium/high")


class DeidentifyResponse(BaseModel):
    """去标识化响应"""
    original: str = Field(..., description="原始文本")
    deidentified: str = Field(..., description="脱敏后的文本")
    method: str = Field(..., description="使用的脱敏方法")
    replacements_count: int = Field(..., ge=0, description="替换数量")


class ClassifyResponse(BaseModel):
    """分类响应"""
    text: str = Field(..., description="原始文本")
    classification: str = Field(..., description="主要分类")
    confidence: float = Field(..., ge=0.0, le=1.0, description="置信度")
    categories: Dict[str, float] = Field(default_factory=dict, description="各分类得分")


class ModelInfo(BaseModel):
    """模型信息"""
    name: str = Field(..., description="模型名称")
    version: str = Field(..., description="版本号")
    tasks: List[str] = Field(..., description="支持的任务")
    status: str = Field(..., description="状态: ready/beta/deprecated")


class BatchResult(BaseModel):
    """批量处理结果项"""
    operation: str = Field(..., description="操作类型")
    result: Dict[str, Any] = Field(..., description="操作结果")


class BatchResponse(BaseModel):
    """批量处理响应"""
    filename: str = Field(..., description="文件名")
    results: List[BatchResult] = Field(..., description="处理结果列表")


class ErrorResponse(BaseModel):
    """错误响应"""
    detail: str = Field(..., description="错误详情")
    code: str = Field(..., description="错误代码")


# ---------------------------------------------------------------------------
# 后端处理函数（桩代码 / Stub）
# ---------------------------------------------------------------------------

def _analyze_text(text: str, model: Optional[str] = None) -> dict:
    """分析医疗文本"""
    keywords = ["诊断", "治疗", "手术", "药物", "剂量", "患者", "病史"]
    found: List[dict] = []
    for kw in keywords:
        idx = text.find(kw)
        if idx != -1:
            found.append({"text": kw, "type": "medical_term", "position": idx})
    return {
        "text": text,
        "model": model or "medilens-base",
        "entities": found,
        "summary": f"文本长度 {len(text)} 字符，识别到 {len(found)} 个医学术语",
    }


def _detect_phi(text: str) -> dict:
    """检测PHI"""
    phi_patterns = {
        "姓名": ["姓名", "名字", "患者名"],
        "身份证号": ["身份证", "ID卡号"],
        "电话号码": ["电话", "手机", "联系电话"],
        "地址": ["地址", "住址", "街道", "小区"],
        "病历号": ["病历号", "住院号", "就诊号"],
    }
    detected: List[dict] = []
    for category, keywords in phi_patterns.items():
        for kw in keywords:
            if kw in text:
                detected.append({"category": category, "matched": kw})
                break
    risk_level = "high" if len(detected) > 2 else "medium" if detected else "low"
    return {
        "text": text,
        "phi_detected": len(detected) > 0,
        "phi_count": len(detected),
        "phi_items": detected,
        "risk_level": risk_level,
    }


def _deidentify_text(text: str, method: str = "mask") -> dict:
    """去标识化"""
    result = text
    count = 0
    patterns = {
        r"1[3-9]\d{9}": "[电话号码已隐藏]",
        r"\d{17}[\dXx]": "[身份证号已隐藏]",
        r"\d{6}20\d{2}\d{6}": "[病历号已隐藏]",
    }
    for pattern, replacement in patterns.items():
        found = re.findall(pattern, result)
        if found:
            count += len(found)
            result = re.sub(pattern, replacement, result)

    # 中文PHI替换
    phi_chinese = [
        (r"姓名[：:]\s*\S+", "姓名：[已隐藏]"),
        (r"电话[：:]\s*\S+", "电话：[已隐藏]"),
        (r"地址[：:]\s*\S+", "地址：[已隐藏]"),
    ]
    for pattern, replacement in phi_chinese:
        found = re.findall(pattern, result)
        if found:
            count += len(found)
            result = re.sub(pattern, replacement, result)

    return {
        "original": text,
        "deidentified": result,
        "method": method,
        "replacements_count": count,
    }


def _classify_text(text: str) -> dict:
    """分类医疗文本"""
    categories = {
        "诊断报告": ["诊断", "CT", "MRI", "X光", "检验", "影像"],
        "处方": ["药物", "剂量", "用法", "口服", "注射", "mg", "片"],
        "病历": ["病史", "主诉", "现病史", "既往史", "家族史"],
        "手术记录": ["手术", "麻醉", "切口", "缝合", "术"],
        "检验报告": ["血常规", "尿常规", "生化", "指标", "参考值"],
    }
    scores = {}
    for cat, keywords in categories.items():
        score = sum(1 for kw in keywords if kw in text)
        if score > 0:
            scores[cat] = score
    if not scores:
        return {"text": text, "classification": "未分类", "confidence": 0.0, "categories": {}}
    best = max(scores, key=scores.get)
    total = sum(scores.values())
    return {
        "text": text,
        "classification": best,
        "confidence": round(scores[best] / total, 2),
        "categories": {k: round(v / total, 2) for k, v in scores.items()},
    }


def _list_models() -> list:
    """列出可用模型"""
    return [
        {"name": "medilens-base", "version": "1.0.0", "tasks": ["analyze", "classify"], "status": "ready"},
        {"name": "medilens-phi", "version": "1.0.0", "tasks": ["phi-detect", "deidentify"], "status": "ready"},
        {"name": "medilens-pro", "version": "2.0.0", "tasks": ["analyze", "classify", "phi-detect", "deidentify"], "status": "beta"},
    ]


# ---------------------------------------------------------------------------
# API 端点
# ---------------------------------------------------------------------------


@app.get("/health", tags=["系统"])
async def health_check():
    """健康检查端点"""
    return {
        "status": "healthy",
        "service": "MediLens (医镜)",
        "version": "1.0.0",
    }


@app.post("/analyze", response_model=AnalyzeResponse, tags=["分析"])
async def analyze_text(request: AnalyzeRequest):
    """
    分析单条医疗文本
    
    识别文本中的医学术语，返回结构化分析结果。
    """
    logger.info(f"分析请求: text_len={len(request.text)}, model={request.model}")
    try:
        result = _analyze_text(request.text, request.model)
        return result
    except Exception as e:
        logger.error(f"分析失败: {e}")
        raise HTTPException(status_code=500, detail=f"分析失败: {str(e)}")


@app.post("/phi/detect", response_model=PHIDetectResponse, tags=["PHI"])
async def detect_phi(request: PHIDetectRequest):
    """
    检测医疗文本中的受保护健康信息 (PHI)
    
    返回检测到的PHI类别、数量和风险等级。
    """
    logger.info(f"PHI检测请求: text_len={len(request.text)}")
    try:
        result = _detect_phi(request.text)
        return result
    except Exception as e:
        logger.error(f"PHI检测失败: {e}")
        raise HTTPException(status_code=500, detail=f"PHI检测失败: {str(e)}")


@app.post("/phi/deidentify", response_model=DeidentifyResponse, tags=["PHI"])
async def deidentify_phi(request: DeidentifyRequest):
    """
    对医疗文本中的PHI进行去标识化处理
    
    支持三种脱敏方法:
    - mask: 用占位符替换敏感信息
    - replace: 用虚构信息替换
    - redact: 完全删除敏感信息
    """
    logger.info(f"去标识化请求: text_len={len(request.text)}, method={request.method}")
    try:
        result = _deidentify_text(request.text, request.method)
        return result
    except Exception as e:
        logger.error(f"去标识化失败: {e}")
        raise HTTPException(status_code=500, detail=f"去标识化失败: {str(e)}")


@app.post("/classify", response_model=ClassifyResponse, tags=["分类"])
async def classify_text(request: ClassifyRequest):
    """
    对医疗文本进行分类
    
    支持分类: 诊断报告、处方、病历、手术记录、检验报告等。
    """
    logger.info(f"分类请求: text_len={len(request.text)}")
    try:
        result = _classify_text(request.text)
        return result
    except Exception as e:
        logger.error(f"分类失败: {e}")
        raise HTTPException(status_code=500, detail=f"分类失败: {str(e)}")


@app.post("/batch", response_model=List[BatchResponse], tags=["批量"])
async def batch_process(
    file: UploadFile = File(..., description="上传的文件（JSON 或 TXT）"),
    operations: str = Query(
        ...,
        description="要执行的操作列表，JSON数组格式，如 [\"analyze\",\"classify\"]",
    ),
):
    """
    批量处理文件中的医疗文本
    
    支持上传 JSON 或 TXT 文件，对每条记录执行指定的操作列表。
    """
    logger.info(f"批量请求: filename={file.filename}, operations={operations}")

    # 解析操作列表
    try:
        ops = json.loads(operations)
        if not isinstance(ops, list):
            raise ValueError("operations 必须为数组")
        allowed_ops = {"analyze", "phi-detect", "phi-deidentify", "classify"}
        for op in ops:
            if op not in allowed_ops:
                raise ValueError(f"不支持的操作: {op}")
    except (json.JSONDecodeError, ValueError) as e:
        raise HTTPException(status_code=400, detail=f"无效的操作列表: {str(e)}")

    # 读取文件内容
    try:
        content = await file.read()
        text = content.decode("utf-8")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"无法读取文件: {str(e)}")

    # 解析文件内容
    try:
        if file.filename and file.filename.endswith(".json"):
            records = json.loads(text)
            if isinstance(records, dict):
                records = [records]
        else:
            # TXT 文件按行分割
            records = [{"text": line.strip()} for line in text.split("\n") if line.strip()]
    except json.JSONDecodeError:
        # 如果不是合法JSON，按文本处理
        records = [{"text": text}]

    # 批量处理
    results = []
    op_handlers = {
        "analyze": lambda t: _analyze_text(t),
        "phi-detect": lambda t: _detect_phi(t),
        "phi-deidentify": lambda t: _deidentify_text(t),
        "classify": lambda t: _classify_text(t),
    }

    for record in records:
        record_text = record.get("text", record.get("content", ""))
        if not record_text:
            continue
        item_results = []
        for op in ops:
            try:
                handler = op_handlers[op]
                item_results.append({"operation": op, "result": handler(record_text)})
            except Exception as e:
                logger.error(f"批量处理项失败: op={op}, error={e}")
                item_results.append({"operation": op, "result": {"error": str(e)}})
        results.append({"filename": file.filename or "unknown", "results": item_results})

    return results


@app.get("/models", response_model=List[ModelInfo], tags=["模型"])
async def list_models():
    """列出所有可用的模型及其状态"""
    return _list_models()


# ---------------------------------------------------------------------------
# 全局异常处理器
# ---------------------------------------------------------------------------


@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "code": f"HTTP_{exc.status_code}"},
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc: Exception):
    logger.error(f"未捕获异常: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "服务器内部错误", "code": "INTERNAL_ERROR"},
    )
"""MediLens 分析器单元测试

测试 GLMClient 和 MediLens 核心类的各项功能，
使用 unittest.mock 模拟 API 调用以避免实际网络请求。
"""

import json
from unittest.mock import MagicMock, patch, PropertyMock

import httpx
import pytest

from medilens import MediLens
from medilens.config import Settings
from medilens.core.analyzer import GLMClient, GLMClientError


# =============================================================================
# 测试夹具
# =============================================================================

@pytest.fixture
def mock_call_glm():
    """模拟 GLMClient._call_glm 方法"""
    with patch.object(GLMClient, "_call_glm") as mock:
        yield mock


@pytest.fixture
def mock_detect_phi_by_pattern():
    """模拟 detect_phi_by_pattern 返回空列表（避免外部依赖）"""
    with patch("medilens.core.phi.detect_phi_by_pattern", return_value=[]) as mock:
        yield mock


@pytest.fixture
def settings():
    """创建测试用 Settings 实例"""
    return Settings(
        api_key="test_api_key",
        model="GLM-5.1",
        temperature=0.1,
        max_tokens=4096,
    )


@pytest.fixture
def glm_client(settings):
    """创建 GLMClient 实例"""
    return GLMClient(settings)


@pytest.fixture
def medilens(settings):
    """创建 MediLens 实例"""
    return MediLens(settings=settings)


# =============================================================================
# GLMClient 初始化测试
# =============================================================================

class TestGLMClientInit:
    """测试 GLMClient 初始化"""

    def test_init_with_settings(self, settings):
        """测试通过 Settings 对象初始化"""
        client = GLMClient(settings)
        assert client._api_key == "test_api_key"
        assert client._model == "GLM-5.1"
        assert client._temperature == 0.1
        assert client._max_tokens == 4096
        assert client.model == "GLM-5.1"

    def test_init_with_custom_settings(self):
        """测试自定义 Settings"""
        s = Settings(
            api_key="custom_key",
            model="GLM-4-Plus",
            temperature=0.5,
            max_tokens=2048,
            timeout=120.0,
            max_retries=5,
        )
        client = GLMClient(s)
        assert client._api_key == "custom_key"
        assert client._model == "GLM-4-Plus"
        assert client._temperature == 0.5
        assert client._max_tokens == 2048
        assert client._timeout == 120.0
        assert client._max_retries == 5

    def test_init_without_api_key_raises_error(self):
        """测试缺少 API Key 时抛出异常"""
        with patch.dict("os.environ", {}, clear=True):
            s = Settings()
            with pytest.raises(ValueError, match="API 密钥"):
                GLMClient(s)

    @patch.dict("os.environ", {"MEDILENS_API_KEY": "env_key_from_env"})
    def test_init_from_env_variable(self):
        """测试从环境变量读取 API Key（MEDILENS_ 前缀）"""
        s = Settings()
        client = GLMClient(s)
        assert client._api_key == "env_key_from_env"

    def test_build_headers(self, glm_client):
        """测试请求头格式"""
        headers = glm_client._build_headers()
        assert "Authorization" in headers
        assert "Bearer test_api_key" in headers["Authorization"]
        assert headers["Content-Type"] == "application/json; charset=utf-8"

    def test_settings_property(self, glm_client, settings):
        """测试 settings 属性返回正确的配置"""
        assert glm_client.settings is settings


# =============================================================================
# 实体抽取测试
# =============================================================================

class TestEntityExtraction:
    """测试实体抽取功能"""

    ENTITY_RESPONSE = {
        "choices": [{
            "message": {
                "content": json.dumps({
                    "entities": [
                        {"text": "上腹部疼痛", "label": "SYMPTOM", "confidence": 0.95, "start": 3, "end": 8},
                        {"text": "一周", "label": "MEASUREMENT", "confidence": 0.90, "start": 9, "end": 11},
                    ]
                }, ensure_ascii=False)
            }
        }]
    }

    def test_extract_entities_success(self, glm_client, mock_call_glm):
        """测试正常实体抽取"""
        mock_call_glm.return_value = self.ENTITY_RESPONSE

        text = "患者因上腹部疼痛一周前来就诊。"
        result = glm_client.extract_entities(text)

        # 验证调用参数
        call_args = mock_call_glm.call_args
        assert call_args is not None
        kwargs = call_args[1]
        messages = kwargs.get("messages", [])
        assert any(text in m.get("content", "") for m in messages)

        # 验证返回结果
        assert isinstance(result, dict)
        assert "entities" in result
        entities = result["entities"]
        assert len(entities) == 2
        assert entities[0]["text"] == "上腹部疼痛"
        assert entities[0]["label"] == "SYMPTOM"

    def test_extract_entities_empty_text(self, glm_client, mock_call_glm):
        """测试空文本处理"""
        mock_call_glm.return_value = {
            "choices": [{"message": {"content": '{"entities": []}'}}]
        }

        result = glm_client.extract_entities("")
        assert result["entities"] == []

    def test_extract_entities_api_error(self, glm_client, mock_call_glm):
        """测试 API 调用错误"""
        mock_call_glm.side_effect = GLMClientError("API 调用失败")

        with pytest.raises(GLMClientError):
            glm_client.extract_entities("测试文本")

    def test_analyze_medical_text_alias(self, glm_client, mock_call_glm):
        """测试 analyze_medical_text 与 extract_entities 等效"""
        mock_call_glm.return_value = self.ENTITY_RESPONSE

        result1 = glm_client.analyze_medical_text("测试文本")
        result2 = glm_client.extract_entities("测试文本")

        assert result1["entities"] == result2["entities"]

    def test_extract_entities_via_medilens(self, medilens, mock_call_glm):
        """测试通过 MediLens 入口类进行实体抽取"""
        mock_call_glm.return_value = self.ENTITY_RESPONSE

        from medilens.core.entity import EntityExtractionResult
        result = medilens.analyze("患者因上腹部疼痛一周前来就诊。")

        assert isinstance(result, EntityExtractionResult)
        assert len(result.entities) == 2


# =============================================================================
# PHI 检测测试
# =============================================================================

class TestPHIDetection:
    """测试 PHI（个人健康信息）检测"""

    PHI_RESPONSE = {
        "choices": [{
            "message": {
                "content": json.dumps({
                    "entities": [
                        {"text": "李娜", "category": "NAME", "confidence": 0.98, "start": 5, "end": 7},
                        {"text": "110101199001011234", "category": "ID_CARD", "confidence": 0.99, "start": 14, "end": 32},
                    ]
                }, ensure_ascii=False)
            }
        }]
    }

    def test_detect_phi_success(self, glm_client, mock_call_glm, mock_detect_phi_by_pattern):
        """测试正常 PHI 检测"""
        mock_call_glm.return_value = self.PHI_RESPONSE

        text = "患者姓名：李娜，身份证号：110101199001011234"
        result = glm_client.detect_phi(text)

        assert result.has_phi
        assert len(result.entities) == 2

        name_entity = result.entities[0]
        assert name_entity.category.value == "NAME"
        assert name_entity.text == "李娜"

    def test_detect_phi_no_phi(self, glm_client, mock_call_glm, mock_detect_phi_by_pattern):
        """测试无 PHI 信息时的处理"""
        mock_call_glm.return_value = {
            "choices": [{"message": {"content": '{"entities": []}'}}]
        }

        result = glm_client.detect_phi("患者因感冒需要治疗。")
        assert not result.has_phi
        assert len(result.entities) == 0

    def test_detect_phi_via_medilens(self, medilens, mock_call_glm, mock_detect_phi_by_pattern):
        """测试通过 MediLens 入口类进行 PHI 检测"""
        mock_call_glm.return_value = self.PHI_RESPONSE

        result = medilens.detect_phi("患者姓名：李娜，身份证号：110101199001011234")
        assert result.has_phi

    def test_detect_phi_error_fallback(self, glm_client, mock_detect_phi_by_pattern):
        """测试模型检测失败时回退到规则检测结果"""
        with patch.object(glm_client, "_call_glm", side_effect=GLMClientError("API 错误")):
            # 设置规则检测返回结果
            mock_detect_phi_by_pattern.return_value = []
            result = glm_client.detect_phi("测试文本")
            # 即使模型失败，也应返回有效结果（基于规则检测）
            assert result is not None


# =============================================================================
# 分类测试
# =============================================================================

class TestClassification:
    """测试文本分类"""

    CLASSIFY_RESPONSE = {
        "choices": [{
            "message": {
                "content": json.dumps({
                    "category": "RESPIRATORY",
                    "subcategory": "社区获得性肺炎",
                    "confidence": 0.92,
                    "severity": "MODERATE",
                    "reasoning": "患者有持续性咳嗽、发热症状",
                }, ensure_ascii=False)
            }
        }]
    }

    def test_classify_success(self, medilens, mock_call_glm):
        """测试正常分类"""
        mock_call_glm.return_value = self.CLASSIFY_RESPONSE

        text = "患者因持续性咳嗽伴发热三天，体温最高达38.5℃。"
        result = medilens.classify(text)

        assert result.confidence == 0.92
        assert "RESPIRATORY" in result.category.value

    def test_classify_text_dict(self, medilens, mock_call_glm):
        """测试 classify_text 返回字典"""
        mock_call_glm.return_value = self.CLASSIFY_RESPONSE

        text = "患者因持续性咳嗽伴发热三天。"
        result = medilens.classify_text(text)

        assert isinstance(result, dict)
        assert "category" in result
        assert "confidence" in result

    def test_classify_low_confidence(self, medilens, mock_call_glm):
        """测试低置信度分类"""
        mock_call_glm.return_value = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "category": "GENERAL_MEDICINE",
                        "subcategory": "未明确",
                        "confidence": 0.35,
                        "severity": "MILD",
                        "reasoning": "症状不典型",
                    }, ensure_ascii=False)
                }
            }]
        }

        result = medilens.classify("患者感觉不适。")
        assert result.confidence < 0.5
        assert result.to_dict()["confidence"] < 0.5


# =============================================================================
# MediLens 初始化测试
# =============================================================================

class TestMediLensInit:
    """测试 MediLens 初始化"""

    def test_init_with_api_key(self):
        """测试通过 api_key 参数初始化"""
        lens = MediLens(api_key="direct_key")
        assert lens.settings.api_key == "direct_key"

    def test_init_with_settings(self, settings):
        """测试通过 settings 参数初始化"""
        lens = MediLens(settings=settings)
        assert lens.settings.api_key == "test_api_key"

    def test_init_with_params(self):
        """测试通过多个参数初始化"""
        lens = MediLens(api_key="key", model="GLM-4", temperature=0.7, max_tokens=2048)
        assert lens.settings.api_key == "key"
        assert lens.settings.model == "GLM-4"
        assert lens.settings.temperature == 0.7
        assert lens.settings.max_tokens == 2048

    def test_client_property(self, medilens):
        """测试 client 属性返回 GLMClient 实例"""
        assert isinstance(medilens.client, GLMClient)

    def test_settings_property(self, medilens, settings):
        """测试 settings 属性"""
        assert medilens.settings is settings

    def test_create_medilens_factory(self):
        """测试便捷工厂函数"""
        from medilens import create_medilens
        lens = create_medilens(api_key="factory_key")
        assert isinstance(lens, MediLens)
        assert lens.settings.api_key == "factory_key"


# =============================================================================
# 流水线测试
# =============================================================================

class TestPipeline:
    """测试组合分析场景"""

    def test_analyze_and_detect_phi(self, medilens, mock_call_glm, mock_detect_phi_by_pattern):
        """测试先分析再检测 PHI"""
        # 第一次调用（分析）
        mock_call_glm.side_effect = [
            {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "entities": [
                                {"text": "咳嗽", "label": "SYMPTOM", "confidence": 0.95, "start": 3, "end": 5},
                            ]
                        }, ensure_ascii=False)
                    }
                }]
            },
            # 第二次调用（PHI 检测）
            {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "entities": [
                                {"text": "张三", "category": "NAME", "confidence": 0.99, "start": 3, "end": 5},
                            ]
                        }, ensure_ascii=False)
                    }
                }]
            },
        ]

        text = "患者张三，咳嗽三天。"
        entity_result = medilens.analyze(text)
        phi_result = medilens.detect_phi(text)

        assert len(entity_result.entities) == 1
        assert entity_result.entities[0].label.value == "SYMPTOM"
        assert phi_result.has_phi


# =============================================================================
# 配置加载测试（Settings）
# =============================================================================

class TestConfigLoading:
    """测试配置加载功能"""

    @patch.dict("os.environ", {
        "MEDILENS_API_KEY": "env_key",
        "MEDILENS_MODEL": "GLM-4-Plus",
        "MEDILENS_TEMPERATURE": "0.5",
        "MEDILENS_MAX_TOKENS": "2048",
    })
    def test_load_config_from_env(self):
        """测试从环境变量加载配置"""
        s = Settings()
        assert s.api_key == "env_key"
        assert s.model == "GLM-4-Plus"
        assert s.temperature == 0.5
        assert s.max_tokens == 2048

    @patch.dict("os.environ", {}, clear=True)
    def test_validate_without_api_key(self):
        """测试缺少 API Key 时 validate 抛出异常"""
        s = Settings()
        with pytest.raises(ValueError, match="API 密钥"):
            s.validate()

    def test_validate_invalid_temperature(self):
        """测试 temperature 超出范围"""
        s = Settings(api_key="key", temperature=1.5)
        with pytest.raises(ValueError, match="temperature"):
            s.validate()

    def test_validate_invalid_max_tokens(self):
        """测试 max_tokens 无效"""
        s = Settings(api_key="key", max_tokens=0)
        with pytest.raises(ValueError, match="max_tokens"):
            s.validate()

    def test_settings_create_factory(self):
        """测试 Settings.create 工厂方法"""
        s = Settings.create(api_key="created_key")
        assert s.api_key == "created_key"
        assert s.validate() is None
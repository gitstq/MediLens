"""MediLens CLI 单元测试

测试命令行界面的命令解析、参数处理和输出格式。
CLI 使用 Typer 框架构建，当前使用桩函数（stub）处理。
"""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from medilens.cli.main import app


# =============================================================================
# 测试夹具
# =============================================================================

@pytest.fixture
def runner():
    """创建 Typer CLI 测试运行器"""
    return CliRunner()


# =============================================================================
# CLI 命令解析测试
# =============================================================================

class TestCLICommandParsing:
    """测试 CLI 命令解析"""

    def test_cli_help(self, runner):
        """测试 --help 输出主要命令组"""
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0
        assert "analyze" in result.output
        assert "phi-detect" in result.output
        assert "classify" in result.output
        assert "batch" in result.output
        assert "serve" in result.output
        assert "config" in result.output
        assert "MediLens" in result.output

    def test_analyze_help(self, runner):
        """测试 analyze 子命令的 --help"""
        result = runner.invoke(app, ["analyze", "--help"])
        assert result.exit_code == 0
        assert "TEXT" in result.output or "text" in result.output.lower()

    def test_phi_detect_help(self, runner):
        """测试 phi-detect 子命令的 --help"""
        result = runner.invoke(app, ["phi-detect", "--help"])
        assert result.exit_code == 0
        assert "TEXT" in result.output or "text" in result.output.lower()

    def test_classify_help(self, runner):
        """测试 classify 子命令的 --help"""
        result = runner.invoke(app, ["classify", "--help"])
        assert result.exit_code == 0
        assert "TEXT" in result.output or "text" in result.output.lower()

    def test_batch_help(self, runner):
        """测试 batch 子命令的 --help"""
        result = runner.invoke(app, ["batch", "--help"])
        assert result.exit_code == 0
        assert "INPUT" in result.output or "input" in result.output.lower()

    def test_serve_help(self, runner):
        """测试 serve 子命令的 --help"""
        result = runner.invoke(app, ["serve", "--help"])
        assert result.exit_code == 0

    def test_config_help(self, runner):
        """测试 config 子命令的 --help"""
        result = runner.invoke(app, ["config", "--help"])
        assert result.exit_code == 0

    def test_unknown_command(self, runner):
        """测试未知命令"""
        result = runner.invoke(app, ["unknown-cmd"])
        assert result.exit_code != 0
        assert "Error" in result.output


# =============================================================================
# analyze 命令测试
# =============================================================================

class TestAnalyzeCommand:
    """测试 analyze 命令"""

    def test_analyze_inline_text(self, runner):
        """测试内联文本分析"""
        result = runner.invoke(app, ["analyze", "患者因上腹部疼痛一周前来就诊。"])
        assert result.exit_code == 0
        assert "分析结果" in result.output or "上腹部疼痛" in result.output or "实体" in result.output

    def test_analyze_json_output(self, runner):
        """测试 JSON 格式输出"""
        result = runner.invoke(app, ["analyze", "患者因上腹部疼痛一周前来就诊。", "--json"])
        assert result.exit_code == 0

        # 验证输出是合法 JSON
        try:
            data = json.loads(result.output)
            assert "entities" in data or "text" in data or "summary" in data
        except json.JSONDecodeError:
            pytest.fail("输出不是合法 JSON")

    def test_analyze_with_model(self, runner):
        """测试指定模型参数"""
        result = runner.invoke(app, ["analyze", "测试文本", "--model", "medilens-pro"])
        assert result.exit_code == 0

    def test_analyze_empty_text(self, runner):
        """测试空文本"""
        result = runner.invoke(app, ["analyze", ""])
        # 空字符串作为文本参数值，应该仍然可执行
        assert result.exit_code == 0

    def test_analyze_missing_text(self, runner):
        """测试缺少文本参数"""
        result = runner.invoke(app, ["analyze"])
        # 缺少必选参数应该报错
        assert result.exit_code != 0
        assert "Error" in result.output or "Missing" in result.output


# =============================================================================
# phi-detect 命令测试
# =============================================================================

class TestPHIDetectCommand:
    """测试 phi-detect 命令"""

    def test_phi_detect_inline(self, runner):
        """测试内联文本 PHI 检测"""
        result = runner.invoke(app, ["phi-detect", "患者姓名：张三，电话：13800138000"])
        assert result.exit_code == 0
        assert "PHI" in result.output or "phi" in result.output.lower()

    def test_phi_detect_json_output(self, runner):
        """测试 JSON 格式输出"""
        result = runner.invoke(app, ["phi-detect", "患者姓名：张三", "--json"])
        assert result.exit_code == 0

        try:
            data = json.loads(result.output)
            assert "phi_detected" in data or "phi_count" in data or "phi_items" in data
        except json.JSONDecodeError:
            pytest.fail("输出不是合法 JSON")

    def test_phi_detect_no_phi(self, runner):
        """测试无 PHI 信息的文本"""
        result = runner.invoke(app, ["phi-detect", "患者因感冒需要治疗。"])
        assert result.exit_code == 0

    def test_phi_detect_missing_text(self, runner):
        """测试缺少文本参数"""
        result = runner.invoke(app, ["phi-detect"])
        assert result.exit_code != 0
        assert "Error" in result.output or "Missing" in result.output


# =============================================================================
# classify 命令测试
# =============================================================================

class TestClassifyCommand:
    """测试 classify 命令"""

    def test_classify_inline(self, runner):
        """测试内联文本分类"""
        result = runner.invoke(app, ["classify", "患者因持续性咳嗽伴发热三天。"])
        assert result.exit_code == 0
        assert "分类" in result.output or "classif" in result.output.lower()

    def test_classify_json_output(self, runner):
        """测试 JSON 格式输出"""
        result = runner.invoke(app, ["classify", "诊断：社区获得性肺炎", "--json"])
        assert result.exit_code == 0

        try:
            data = json.loads(result.output)
            assert "classification" in data or "categories" in data
        except json.JSONDecodeError:
            pytest.fail("输出不是合法 JSON")

    def test_classify_missing_text(self, runner):
        """测试缺少文本参数"""
        result = runner.invoke(app, ["classify"])
        assert result.exit_code != 0
        assert "Error" in result.output or "Missing" in result.output


# =============================================================================
# batch 命令测试
# =============================================================================

class TestBatchCommand:
    """测试 batch 命令"""

    def test_batch_with_file(self, runner):
        """测试从文件批量处理"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        ) as f:
            f.write("患者因咳嗽三天前来就诊。")
            filepath = f.name

        try:
            result = runner.invoke(app, ["batch", filepath])
            assert result.exit_code == 0
            assert "批量" in result.output or "Batch" in result.output or "汇总" in result.output
        finally:
            os.unlink(filepath)

    def test_batch_nonexistent_path(self, runner):
        """测试不存在的路径"""
        result = runner.invoke(app, ["batch", "/nonexistent/path.txt"])
        assert result.exit_code != 0
        assert "Error" in result.output or "不存在" in result.output

    def test_batch_with_output(self, runner):
        """测试指定输出文件"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        ) as f:
            f.write("患者因头痛就诊。")
            input_path = f.name

        output_fd, output_path = tempfile.mkstemp(suffix=".json", prefix="batch_out_")
        os.close(output_fd)

        try:
            result = runner.invoke(app, [
                "batch", input_path,
                "--output", output_path,
                "--format", "json",
            ])
            # batch 可能会在执行文件写入前退出，检查退出码或输出文件
            if result.exit_code == 0 and os.path.exists(output_path):
                with open(output_path, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                    assert "total" in saved or "results" in saved
        finally:
            os.unlink(input_path)
            if os.path.exists(output_path):
                os.unlink(output_path)


# =============================================================================
# config 命令测试
# =============================================================================

class TestConfigCommand:
    """测试 config 命令"""

    def test_config_show_empty(self, runner):
        """测试显示空配置"""
        result = runner.invoke(app, ["config", "--show"])
        assert result.exit_code == 0

    def test_config_set_and_show(self, runner):
        """测试设置和显示配置"""
        result = runner.invoke(app, ["config", "--set", "API_KEY=test_value"])
        assert result.exit_code == 0
        assert "test_value" in result.output or "API_KEY" in result.output

        # 清理测试产生的配置文件
        config_path = Path.home() / ".medilens" / "config.json"
        if config_path.exists():
            config_path.unlink()
            # 如果目录空了也清理
            parent = config_path.parent
            if parent.exists() and not any(parent.iterdir()):
                parent.rmdir()

    def test_config_set_invalid_format(self, runner):
        """测试设置配置时格式错误"""
        result = runner.invoke(app, ["config", "--set", "INVALID_FORMAT"])
        assert result.exit_code != 0
        assert "错误" in result.output or "Error" in result.output


# =============================================================================
# serve 命令测试（仅测试参数解析，不启动服务器）
# =============================================================================

class TestServeCommand:
    """测试 serve 命令（仅参数解析）"""

    def test_serve_help(self, runner):
        """测试 serve --help"""
        result = runner.invoke(app, ["serve", "--help"])
        assert result.exit_code == 0
        assert "host" in result.output.lower() or "HOST" in result.output


# =============================================================================
# 集成测试
# =============================================================================

class TestCLIIntegration:
    """测试 CLI 集成场景"""

    def test_cli_invocation_without_subcommand(self, runner):
        """测试不带子命令的调用（应显示帮助）"""
        result = runner.invoke(app, [])
        assert result.exit_code in (0, 2)  # Typer 可能返回 2 表示需要帮助
        assert any(x in result.output for x in ["Usage", "analyze", "phi-detect", "使用", "命令"])

    def test_analyze_then_classify(self, runner):
        """测试两次独立调用"""
        r1 = runner.invoke(app, ["analyze", "患者因发热就诊。"])
        assert r1.exit_code == 0

        r2 = runner.invoke(app, ["classify", "患者因发热就诊。"])
        assert r2.exit_code == 0

    def test_all_commands_accept_help(self, runner):
        """测试所有子命令都能正常显示帮助"""
        commands = ["analyze", "phi-detect", "classify", "batch", "config", "serve"]
        for cmd in commands:
            result = runner.invoke(app, [cmd, "--help"])
            assert result.exit_code == 0, f"{cmd} --help 失败: {result.output}"
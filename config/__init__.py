"""
医镜 (MediLens) - 配置模块

管理全局配置项，支持环境变量加载和 .env 文件读取。
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# 默认配置值
DEFAULT_MODEL = "GLM-5.1"
"""默认使用的 GLM 模型名称"""

DEFAULT_TEMPERATURE = 0.3
"""默认生成温度参数，较低的值适用于医疗场景以保证确定性"""

DEFAULT_MAX_TOKENS = 4096
"""每次 API 调用的默认最大输出 Token 数"""

DEFAULT_TIMEOUT = 60.0
"""API 请求超时时间（秒）"""

DEFAULT_MAX_RETRIES = 3
"""API 请求最大重试次数"""

ENV_PREFIX = "MEDILENS_"
"""环境变量前缀"""


@dataclass
class Settings:
    """MediLens 全局配置。

    配置项可通过环境变量加载，优先级：显式传入 > 环境变量 > .env 文件 > 默认值。

    环境变量对照表：
        MEDILENS_API_KEY: GLM API 密钥
        MEDILENS_API_BASE: GLM API 基础地址（可选）
        MEDILENS_MODEL: 模型名称
        MEDILENS_TEMPERATURE: 生成温度
        MEDILENS_MAX_TOKENS: 最大输出 Token 数
        MEDILENS_TIMEOUT: 请求超时时间（秒）
        MEDILENS_MAX_RETRIES: 最大重试次数
    """

    api_key: str = ""
    """GLM API 密钥"""

    api_base: str = "https://open.bigmodel.cn/api/paas/v4"
    """GLM API 基础地址"""

    model: str = DEFAULT_MODEL
    """模型名称"""

    temperature: float = DEFAULT_TEMPERATURE
    """生成温度 (0.0 ~ 1.0)"""

    max_tokens: int = DEFAULT_MAX_TOKENS
    """最大输出 Token 数"""

    timeout: float = DEFAULT_TIMEOUT
    """请求超时时间（秒）"""

    max_retries: int = DEFAULT_MAX_RETRIES
    """最大重试次数"""

    _env_file_loaded: bool = field(default=False, repr=False, init=False)
    """标记是否已加载 .env 文件"""

    def __post_init__(self) -> None:
        """初始化后自动从环境变量加载。"""
        self._load_from_env()

    def _load_from_env(self) -> None:
        """从环境变量加载配置，仅在对应字段未显式设置时生效。"""
        env_map = {
            "api_key": ("MEDILENS_API_KEY", str),
            "api_base": ("MEDILENS_API_BASE", str),
            "model": ("MEDILENS_MODEL", str),
            "temperature": ("MEDILENS_TEMPERATURE", float),
            "max_tokens": ("MEDILENS_MAX_TOKENS", int),
            "timeout": ("MEDILENS_TIMEOUT", float),
            "max_retries": ("MEDILENS_MAX_RETRIES", int),
        }

        for field_name, (env_name, cast_type) in env_map.items():
            env_value = os.environ.get(env_name)
            if env_value is not None and env_value.strip():
                try:
                    if cast_type is bool:
                        setattr(self, field_name, env_value.lower() in ("true", "1", "yes"))
                    else:
                        setattr(self, field_name, cast_type(env_value))
                except (ValueError, TypeError):
                    print(
                        f"[警告] 环境变量 {env_name}='{env_value}' 无法转换为 {cast_type.__name__}，已忽略",
                        file=sys.stderr,
                    )

    def load_dotenv(self, dotenv_path: Optional[Path] = None) -> bool:
        """从 .env 文件加载配置。

        Args:
            dotenv_path: .env 文件路径，为 None 时自动搜索当前目录和父目录

        Returns:
            是否成功加载了 .env 文件
        """
        if dotenv_path is None:
            dotenv_path = self._find_dotenv()

        if dotenv_path is None or not dotenv_path.exists():
            return False

        loaded = False
        with open(dotenv_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip("\"'").strip()
                if key.startswith(ENV_PREFIX):
                    os.environ.setdefault(key, value)
                    loaded = True

        if loaded:
            self._load_from_env()
            self._env_file_loaded = True

        return loaded

    @staticmethod
    def _find_dotenv() -> Optional[Path]:
        """从当前目录向上搜索 .env 文件。

        Returns:
            .env 文件路径，未找到时返回 None
        """
        start = Path.cwd()
        for current in [start] + list(start.parents):
            candidate = current / ".env"
            if candidate.exists():
                return candidate
        return None

    def validate(self) -> None:
        """验证配置是否有效，无效时抛出异常。"""
        if not self.api_key:
            msg = (
                "GLM API 密钥未配置。请通过以下方式之一设置：\n"
                "  1. 设置环境变量 MEDILENS_API_KEY\n"
                "  2. 在项目根目录创建 .env 文件并添加 MEDILENS_API_KEY=your_key\n"
                "  3. 直接传入 Settings(api_key='your_key')"
            )
            raise ValueError(msg)

        if not 0.0 <= self.temperature <= 1.0:
            msg = f"temperature 必须在 [0.0, 1.0] 范围内，当前值为 {self.temperature}"
            raise ValueError(msg)

        if self.max_tokens < 1:
            msg = f"max_tokens 必须大于 0，当前值为 {self.max_tokens}"
            raise ValueError(msg)

    @classmethod
    def create(cls, **kwargs) -> Settings:
        """便捷工厂方法，创建并验证配置。

        Args:
            **kwargs: 直接传入的配置项

        Returns:
            已验证的 Settings 实例
        """
        instance = cls(**kwargs)
        instance.validate()
        return instance


# 全局默认配置实例
settings = Settings()
"""全局默认配置实例"""


__all__ = [
    "DEFAULT_MODEL",
    "DEFAULT_TEMPERATURE",
    "DEFAULT_MAX_TOKENS",
    "DEFAULT_TIMEOUT",
    "DEFAULT_MAX_RETRIES",
    "Settings",
    "settings",
]
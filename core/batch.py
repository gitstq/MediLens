"""
医镜 (MediLens) - 批量处理模块

提供对 CSV、JSON、TXT、XLSX 等格式文件的批量医疗 NLP 分析能力，
支持并发处理、进度显示和多种输出格式。
"""

from __future__ import annotations

import asyncio
import csv
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

from rich.console import Console
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)

console = Console()


class BatchProcessingError(Exception):
    """批量处理错误。"""


@dataclass
class BatchResult:
    """单条文本的处理结果。

    Attributes:
        index: 序号
        input_text: 原始输入文本
        success: 是否处理成功
        result: 处理结果字典
        error: 错误信息（失败时）
    """

    index: int
    input_text: str
    success: bool = True
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典。"""
        return {
            "index": self.index,
            "input_text": self.input_text,
            "success": self.success,
            "result": self.result,
            "error": self.error,
        }


@dataclass
class BatchSummary:
    """批量处理汇总信息。"""

    total: int = 0
    """总处理数"""

    success: int = 0
    """成功数"""

    failed: int = 0
    """失败数"""

    total_time: float = 0.0
    """总耗时（秒）"""

    avg_time: float = 0.0
    """平均每项耗时（秒）"""

    output_path: Optional[str] = None
    """输出文件路径"""

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典。"""
        return {
            "total": self.total,
            "success": self.success,
            "failed": self.failed,
            "total_time_seconds": round(self.total_time, 2),
            "avg_time_seconds": round(self.avg_time, 3),
            "output_path": self.output_path,
        }


class BatchProcessor:
    """批量医疗文本处理器。

    支持多种文件格式输入和输出，使用 asyncio 实现并发处理。

    Args:
        client: GLMClient 实例
        max_concurrency: 最大并发 API 请求数
        show_progress: 是否显示进度条
    """

    SUPPORTED_INPUT_FORMATS = {".csv", ".json", ".txt", ".xlsx"}
    SUPPORTED_OUTPUT_FORMATS = {"json", "csv"}

    def __init__(
        self,
        client,
        max_concurrency: int = 5,
        show_progress: bool = True,
    ) -> None:
        self._client = client
        self._max_concurrency = max_concurrency
        self._show_progress = show_progress

    def process_texts(
        self,
        texts: Union[List[str], str, Path],
        *,
        output_format: str = "json",
        output_path: Optional[str] = None,
        process_fn: Optional[str] = None,
        **kwargs,
    ) -> List[Dict[str, Any]]:
        """批量处理文本列表或文件。

        Args:
            texts: 文本列表或文件路径
            output_format: 输出格式 ("json" 或 "csv")
            output_path: 输出文件路径（可选）
            process_fn: 处理函数名称，默认使用 analyze_medical_text
            **kwargs: 传递给分析函数的参数

        Returns:
            处理结果列表

        Raises:
            BatchProcessingError: 处理过程中发生无法恢复的错误
        """
        # 如果 texts 是文件路径，先读取
        input_texts = self._resolve_input(texts) if isinstance(texts, (str, Path)) else texts

        if not input_texts:
            console.print("[yellow]警告: 输入为空，跳过处理[/yellow]")
            return []

        total = len(input_texts)
        process_fn = process_fn or "analyze_medical_text"

        if output_format not in self.SUPPORTED_OUTPUT_FORMATS:
            msg = f"不支持的输出格式: {output_format}，请使用 {self.SUPPORTED_OUTPUT_FORMATS}"
            raise ValueError(msg)

        # 执行处理
        results = asyncio.run(
            self._process_all(input_texts, process_fn=process_fn, **kwargs)
        )

        # 生成摘要
        summary = self._compute_summary(results, output_path)
        self._print_summary(summary)

        # 导出结果
        if output_path:
            self._export(results, output_format, output_path)

        return [r.to_dict() for r in results]

    def process_file(
        self,
        file_path: Union[str, Path],
        *,
        text_column: str = "text",
        output_format: str = "json",
        output_path: Optional[str] = None,
        **kwargs,
    ) -> List[Dict[str, Any]]:
        """处理单个文件。

        Args:
            file_path: 文件路径
            text_column: CSV/Excel 中文本列的列名
            output_format: 输出格式
            output_path: 输出路径
            **kwargs: 额外参数

        Returns:
            处理结果列表
        """
        texts = self._read_file(Path(file_path), text_column=text_column)
        return self.process_texts(
            texts,
            output_format=output_format,
            output_path=output_path or str(Path(file_path).with_suffix(f".{output_format}")),
            **kwargs,
        )

    # ---- 内部方法 ----

    def _resolve_input(self, path: Union[str, Path]) -> List[str]:
        """解析输入路径为文本列表。"""
        p = Path(path)
        if not p.exists():
            msg = f"输入文件不存在: {p}"
            raise FileNotFoundError(msg)

        if p.suffix == ".txt":
            return self._read_txt(p)
        if p.suffix == ".json":
            return self._read_json(p)
        if p.suffix == ".csv":
            return self._read_csv(p)
        if p.suffix == ".xlsx":
            return self._read_xlsx(p)

        msg = f"不支持的文件格式: {p.suffix}，支持的格式: {self.SUPPORTED_INPUT_FORMATS}"
        raise ValueError(msg)

    def _read_txt(self, path: Path) -> List[str]:
        """读取 TXT 文件，每行作为一条输入。"""
        with open(path, encoding="utf-8") as f:
            lines = [line.strip() for line in f if line.strip()]
        if not lines:
            console.print(f"[yellow]警告: TXT 文件为空: {path}[/yellow]")
        return lines

    def _read_json(self, path: Path) -> List[str]:
        """读取 JSON 文件。支持数组和对象数组。"""
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        if isinstance(data, list):
            # 尝试从每个元素提取文本
            texts: List[str] = []
            for item in data:
                if isinstance(item, str):
                    texts.append(item)
                elif isinstance(item, dict):
                    # 尝试常见字段名
                    for key in ("text", "content", "文本", "内容", "sentence"):
                        if key in item:
                            texts.append(str(item[key]))
                            break
            return texts

        if isinstance(data, dict):
            # 尝试从 dict 中提取文本列表
            for key in ("texts", "data", "sentences", "samples"):
                if key in data and isinstance(data[key], list):
                    return [str(t) for t in data[key]]

        msg = f"无法从 JSON 文件中提取文本列表: {path}"
        raise ValueError(msg)

    def _read_csv(self, path: Path, text_column: str = "text") -> List[str]:
        """读取 CSV 文件。"""
        texts: List[str] = []
        with open(path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if text_column not in reader.fieldnames:
                # 尝试自动检测文本列
                candidates = ["text", "content", "文本", "内容", "sentence", "texts"]
                for col in reader.fieldnames or []:
                    if col in candidates:
                        text_column = col
                        break
                else:
                    # 使用第一列
                    text_column = reader.fieldnames[0] if reader.fieldnames else "text"

            for row in reader:
                texts.append(row.get(text_column, "").strip())

        return [t for t in texts if t]

    def _read_xlsx(self, path: Path, text_column: str = "text") -> List[str]:
        """读取 XLSX 文件。需要 openpyxl 库。"""
        try:
            import openpyxl
        except ImportError:
            msg = (
                "读取 XLSX 文件需要 openpyxl 库，请安装：pip install openpyxl"
            )
            raise ImportError(msg) from None

        wb = openpyxl.load_workbook(path, read_only=True)
        ws = wb.active

        texts: List[str] = []
        header: Optional[list] = None
        col_idx = 0

        for row in ws.iter_rows(values_only=True):
            if header is None:
                # 检测表头
                header = [str(c).strip() if c else "" for c in row]
                candidates = ["text", "content", "文本", "内容", "sentence"]
                for i, h in enumerate(header):
                    if h.lower() in candidates or h.strip() in candidates:
                        col_idx = i
                        break
                continue

            if row and len(row) > col_idx and row[col_idx]:
                texts.append(str(row[col_idx]).strip())

        wb.close()
        return texts

    def _read_file(self, path: Path, text_column: str = "text") -> List[str]:
        """读取文件并返回文本列表。"""
        if path.suffix == ".csv":
            return self._read_csv(path, text_column)
        if path.suffix == ".xlsx":
            return self._read_xlsx(path, text_column)
        return self._resolve_input(path)

    async def _process_all(
        self,
        texts: Sequence[str],
        process_fn: str = "analyze_medical_text",
        **kwargs,
    ) -> List[BatchResult]:
        """并发处理所有文本。"""
        sem = asyncio.Semaphore(self._max_concurrency)
        results: List[BatchResult] = []

        progress = None
        task_id = None

        if self._show_progress:
            progress = Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
                TextColumn("({task.completed}/{task.total})"),
                TimeElapsedColumn(),
                TimeRemainingColumn(),
                console=console,
            )
            progress.start()
            task_id = progress.add_task(
                "[cyan]处理医疗文本...[/cyan]",
                total=len(texts),
            )

        async def _process_one(index: int, text: str) -> BatchResult:
            async with sem:
                try:
                    loop = asyncio.get_running_loop()

                    if process_fn == "analyze_medical_text":
                        result = await loop.run_in_executor(
                            None, self._client.analyze_medical_text, text
                        )
                    elif process_fn == "extract_entities":
                        result = await loop.run_in_executor(
                            None, self._client.extract_entities, text
                        )
                    elif process_fn == "detect_phi":
                        # detect_phi 返回 PHIDetectionResult 对象
                        phi_result = await loop.run_in_executor(
                            None, self._client.detect_phi, text
                        )
                        result = phi_result.to_dict()
                    elif process_fn == "classify_text":
                        result = await loop.run_in_executor(
                            None, self._client.classify_text, text
                        )
                    else:
                        # 通用调用
                        fn = getattr(self._client, process_fn, None)
                        if fn is None:
                            msg = f"GLMClient 没有方法: {process_fn}"
                            raise AttributeError(msg)
                        result = await loop.run_in_executor(None, fn, text)

                    return BatchResult(
                        index=index,
                        input_text=text,
                        success=True,
                        result=result,
                    )

                except Exception as exc:
                    return BatchResult(
                        index=index,
                        input_text=text,
                        success=False,
                        error=str(exc),
                    )

                finally:
                    if progress and task_id is not None:
                        progress.update(task_id, advance=1)

        tasks = [_process_one(i, t) for i, t in enumerate(texts)]
        results = await asyncio.gather(*tasks)

        if progress and task_id is not None:
            progress.update(task_id, completed=len(texts))
            progress.stop()

        return results

    def _compute_summary(
        self,
        results: List[BatchResult],
        output_path: Optional[str] = None,
    ) -> BatchSummary:
        """计算批量处理摘要。"""
        total = len(results)
        success = sum(1 for r in results if r.success)
        failed = total - success

        return BatchSummary(
            total=total,
            success=success,
            failed=failed,
            output_path=output_path,
        )

    @staticmethod
    def _print_summary(summary: BatchSummary) -> None:
        """打印处理结果摘要。"""
        console.print()
        console.print("[bold cyan]━━━━━ 批量处理完成 ━━━━━[/bold cyan]")
        console.print(f"  总数: {summary.total}")
        console.print(f"  [green]成功: {summary.success}[/green]")
        if summary.failed > 0:
            console.print(f"  [red]失败: {summary.failed}[/red]")
        if summary.output_path:
            console.print(f"  输出: {summary.output_path}")
        console.print("[bold cyan]━━━━━━━━━━━━━━━━━━━━━[/bold cyan]")
        console.print()

    @staticmethod
    def _export(
        results: List[BatchResult],
        output_format: str,
        output_path: str,
    ) -> None:
        """将结果导出到文件。"""
        output_dir = Path(output_path).parent
        if not output_dir.exists():
            output_dir.mkdir(parents=True, exist_ok=True)

        if output_format == "json":
            BatchProcessor._export_json(results, output_path)
        elif output_format == "csv":
            BatchProcessor._export_csv(results, output_path)

    @staticmethod
    def _export_json(results: List[BatchResult], output_path: str) -> None:
        """导出为 JSON 格式。"""
        data = {
            "metadata": {
                "total": len(results),
                "success": sum(1 for r in results if r.success),
                "failed": sum(1 for r in results if not r.success),
            },
            "results": [r.to_dict() for r in results],
        }

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        console.print(f"[green]结果已导出至: {output_path}[/green]")

    @staticmethod
    def _export_csv(results: List[BatchResult], output_path: str) -> None:
        """导出为 CSV 格式。"""
        with open(output_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["index", "input_text", "success", "entities", "error"])

            for r in results:
                entities_str = ""
                if r.success and r.result:
                    entities = r.result.get("entities", [])
                    entities_str = json.dumps(entities, ensure_ascii=False)

                writer.writerow([
                    r.index,
                    r.input_text,
                    r.success,
                    entities_str,
                    r.error or "",
                ])

        console.print(f"[green]结果已导出至: {output_path}[/green]")


def create_batch_processor(
    client,
    max_concurrency: int = 5,
    show_progress: bool = True,
) -> BatchProcessor:
    """创建批量处理器的便捷函数。

    Args:
        client: GLMClient 实例
        max_concurrency: 最大并发数
        show_progress: 是否显示进度条

    Returns:
        BatchProcessor 实例
    """
    return BatchProcessor(
        client=client,
        max_concurrency=max_concurrency,
        show_progress=show_progress,
    )
"""
MediLens (医镜) - 命令行界面
CLI层使用 Typer + Rich 提供美观的终端交互体验
"""

import json
import sys
from pathlib import Path
from typing import Optional, List
from enum import Enum

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.syntax import Syntax
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.markdown import Markdown
from rich import box

app = typer.Typer(
    name="medilens",
    help="MediLens (医镜) - 智能医疗文本分析工具",
    add_completion=False,
)

console = Console()


# ---------------------------------------------------------------------------
# 类型定义
# ---------------------------------------------------------------------------

class OutputFormat(str, Enum):
    """输出格式枚举"""
    text = "text"
    json = "json"


class SeverityLevel(str, Enum):
    """严重级别枚举"""
    info = "info"
    warning = "warning"
    error = "error"
    critical = "critical"


# ---------------------------------------------------------------------------
# 模拟后端处理函数（桩代码 / Stub）
# 实际部署时应替换为真实模型调用
# ---------------------------------------------------------------------------

def _stub_analyze(text: str, model: Optional[str] = None) -> dict:
    """分析医疗文本（桩函数）"""
    keywords = ["诊断", "治疗", "手术", "药物", "剂量", "患者", "病史"]
    found = [kw for kw in keywords if kw in text]
    return {
        "text": text,
        "model": model or "medilens-base",
        "entities": [
            {"text": kw, "type": "medical_term", "position": text.index(kw)}
            for kw in found
        ],
        "summary": f"文本长度 {len(text)} 字符，识别到 {len(found)} 个医学术语",
    }


def _stub_phi_detect(text: str) -> dict:
    """检测PHI（桩函数）"""
    phi_patterns = {
        "姓名": ["姓名", "名字", "患者名"],
        "身份证号": ["身份证", "ID"],
        "电话号码": ["电话", "手机", "1"],
        "地址": ["地址", "住址", "街道"],
        "病历号": ["病历号", "住院号"],
    }
    detected = []
    for category, keywords in phi_patterns.items():
        for kw in keywords:
            if kw in text:
                detected.append({"category": category, "matched": kw})
                break
    return {
        "text": text,
        "phi_detected": len(detected) > 0,
        "phi_count": len(detected),
        "phi_items": detected,
        "risk_level": "high" if len(detected) > 2 else "medium" if detected else "low",
    }


def _stub_classify(text: str) -> dict:
    """分类医疗文本（桩函数）"""
    categories = {
        "诊断报告": ["诊断", "CT", "MRI", "X光", "检验"],
        "处方": ["药物", "剂量", "用法", "口服", "注射"],
        "病历": ["病史", "主诉", "现病史", "既往史"],
        "手术记录": ["手术", "麻醉", "切口", "缝合"],
        "检验报告": ["血常规", "尿常规", "生化", "指标"],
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


def _stub_deidentify(text: str, method: str = "mask") -> dict:
    """去标识化PHI（桩函数）"""
    import re
    # 简单模拟脱敏
    result = text
    replacements = {
        r"1[3-9]\d{9}": "[电话号码已隐藏]",
        r"\d{17}[\dXx]": "[身份证号已隐藏]",
        r"姓名[：:]\s*\S+": "姓名：[已隐藏]",
    }
    for pattern, replacement in replacements.items():
        result = re.sub(pattern, replacement, result)
    return {
        "original": text,
        "deidentified": result,
        "method": method,
        "replacements_count": sum(1 for p in replacements if re.search(p, text)),
    }


def _stub_models() -> list:
    """列出可用模型"""
    return [
        {"name": "medilens-base", "version": "1.0.0", "tasks": ["analyze", "classify"], "status": "ready"},
        {"name": "medilens-phi", "version": "1.0.0", "tasks": ["phi-detect", "deidentify"], "status": "ready"},
        {"name": "medilens-pro", "version": "2.0.0", "tasks": ["analyze", "classify", "phi-detect", "deidentify"], "status": "beta"},
    ]


# ---------------------------------------------------------------------------
# 颜色辅助
# ---------------------------------------------------------------------------

_SEVERITY_COLORS = {
    "low": "green",
    "medium": "yellow",
    "high": "red",
    "critical": "bold red",
    "info": "blue",
    "warning": "yellow",
    "error": "red",
}


def _color_for_severity(severity: str) -> str:
    return _SEVERITY_COLORS.get(severity, "white")


def _print_json(data) -> None:
    """以JSON格式输出"""
    console.print(json.dumps(data, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# CLI 命令
# ---------------------------------------------------------------------------


@app.command()
def analyze(
    text: str = typer.Argument(..., help="待分析的医疗文本"),
    model: Optional[str] = typer.Option(None, "--model", "-m", help="使用的模型名称"),
    json_output: bool = typer.Option(False, "--json", help="以JSON格式输出"),
):
    """分析单条医疗文本，提取医学术语和实体"""
    with console.status("[bold blue]正在分析医疗文本..."):
        result = _stub_analyze(text, model)

    if json_output:
        _print_json(result)
        return

    console.print()
    console.print(Panel(f"[bold cyan]{result['summary']}[/]", title="分析结果", border_style="cyan"))
    
    if result["entities"]:
        table = Table(title="识别到的实体", box=box.ROUNDED, header_style="bold cyan")
        table.add_column("实体", style="white")
        table.add_column("类型", style="yellow")
        table.add_column("位置", style="dim")
        for ent in result["entities"]:
            table.add_row(ent["text"], ent["type"], str(ent["position"]))
        console.print(table)
    else:
        console.print("[yellow]未识别到医学术语[/]")


@app.command(name="phi-detect")
def phi_detect(
    text: str = typer.Argument(..., help="待检测的医疗文本"),
    json_output: bool = typer.Option(False, "--json", help="以JSON格式输出"),
):
    """检测医疗文本中的受保护健康信息（PHI）"""
    with console.status("[bold red]正在检测PHI..."):
        result = _stub_phi_detect(text)

    if json_output:
        _print_json(result)
        return

    risk_color = _color_for_severity(result["risk_level"])
    console.print()
    console.print(
        Panel(
            f"风险等级: [{risk_color}]{result['risk_level'].upper()}[/]\n"
            f"检测到 [bold]{result['phi_count']}[/] 项PHI信息",
            title="PHI检测结果",
            border_style=risk_color,
        )
    )

    if result["phi_items"]:
        table = Table(title="PHI详情", box=box.ROUNDED, header_style="bold red")
        table.add_column("类别", style="white")
        table.add_column("匹配关键词", style="yellow")
        for item in result["phi_items"]:
            table.add_row(item["category"], item["matched"])
        console.print(table)


@app.command()
def classify(
    text: str = typer.Argument(..., help="待分类的医疗文本"),
    json_output: bool = typer.Option(False, "--json", help="以JSON格式输出"),
):
    """对医疗文本进行分类"""
    with console.status("[bold green]正在分类医疗文本..."):
        result = _stub_classify(text)

    if json_output:
        _print_json(result)
        return

    console.print()
    console.print(
        Panel(
            f"分类: [bold green]{result['classification']}[/]\n"
            f"置信度: [bold]{result['confidence']:.0%}[/]",
            title="文本分类结果",
            border_style="green",
        )
    )

    if result.get("categories"):
        table = Table(title="分类详情", box=box.ROUNDED, header_style="bold green")
        table.add_column("类别", style="white")
        table.add_column("置信度", style="yellow")
        for cat, score in result["categories"].items():
            bar = "█" * int(score * 20) + "░" * (20 - int(score * 20))
            table.add_row(cat, f"{score:.0%}  {bar}")
        console.print(table)


@app.command()
def batch(
    input: str = typer.Argument(..., help="输入文件路径或目录"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="输出文件路径"),
    format: OutputFormat = typer.Option(OutputFormat.text, "--format", "-f", help="输出格式"),
    json_output: bool = typer.Option(False, "--json", help="以JSON格式输出全局结果"),
):
    """批量处理文件中的医疗文本"""
    input_path = Path(input)
    if not input_path.exists():
        console.print(f"[bold red]错误: 路径不存在: {input}[/]")
        raise typer.Exit(code=1)

    # 收集待处理文件
    files: List[Path] = []
    if input_path.is_file():
        files = [input_path]
    else:
        files = list(input_path.glob("*.txt")) + list(input_path.glob("*.json"))

    if not files:
        console.print(f"[yellow]警告: 在 {input} 中未找到 .txt 或 .json 文件[/]")
        raise typer.Exit(code=0)

    results = []
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        console=console,
    ) as progress:
        task = progress.add_task("[cyan]批量处理中...", total=len(files))
        for file in files:
            try:
                text_content = file.read_text("utf-8").strip()
                analysis = _stub_analyze(text_content)
                phi = _stub_phi_detect(text_content)
                cls = _stub_classify(text_content)
                results.append({
                    "file": str(file),
                    "analyze": analysis,
                    "phi": phi,
                    "classify": cls,
                })
                progress.advance(task)
            except Exception as e:
                console.print(f"[red]处理文件 {file} 失败: {e}[/]")
                progress.advance(task)

    if json_output:
        _print_json({"total": len(results), "results": results})
        return

    # 输出汇总表格
    summary_table = Table(title="批量处理结果汇总", box=box.ROUNDED, header_style="bold cyan")
    summary_table.add_column("文件", style="white")
    summary_table.add_column("实体数", style="yellow")
    summary_table.add_column("PHI风险", style="red")
    summary_table.add_column("分类", style="green")
    for r in results:
        phi_risk = r["phi"]["risk_level"]
        risk_color = _color_for_severity(phi_risk)
        summary_table.add_row(
            Path(r["file"]).name,
            str(len(r["analyze"]["entities"])),
            f"[{risk_color}]{phi_risk}[/]",
            r["classify"]["classification"],
        )
    console.print(summary_table)

    # 保存到输出文件
    if output:
        output_path = Path(output)
        if format == OutputFormat.json:
            output_path.write_text(
                json.dumps({"total": len(results), "results": results}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        else:
            lines = []
            for r in results:
                lines.append(f"=== {r['file']} ===")
                lines.append(f"  分析: {r['analyze']['summary']}")
                lines.append(f"  PHI风险: {r['phi']['risk_level']}")
                lines.append(f"  分类: {r['classify']['classification']}")
                lines.append("")
            output_path.write_text("\n".join(lines), encoding="utf-8")
        console.print(f"\n[green]结果已保存至: {output_path.resolve()}[/]")


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", "--host", "-H", help="绑定主机地址"),
    port: int = typer.Option(8000, "--port", "-p", help="绑定端口"),
    reload: bool = typer.Option(False, "--reload", "-r", help="启用热重载"),
):
    """启动 MediLens Web 服务器"""
    try:
        import uvicorn
    except ImportError:
        console.print("[bold red]错误: 需要安装 uvicorn[/]")
        console.print("运行: [yellow]pip install uvicorn[/]")
        raise typer.Exit(code=1)

    console.print(
        Panel(
            f"[bold green]MediLens (医镜) Web 服务器[/]\n"
            f"[cyan]地址:[/] http://{host}:{port}\n"
            f"[cyan]文档:[/] http://{host}:{port}/docs\n"
            f"[cyan]热重载:[/] {'[green]启用[/]' if reload else '[yellow]禁用[/]'}",
            title="服务器信息",
            border_style="green",
        )
    )
    uvicorn.run(
        "medilens.api.app:app",
        host=host,
        port=port,
        reload=reload,
    )


@app.command()
def config(
    show: bool = typer.Option(False, "--show", help="显示当前配置"),
    set: Optional[str] = typer.Option(None, "--set", help="设置配置项 KEY=VALUE"),
    json_output: bool = typer.Option(False, "--json", help="以JSON格式输出"),
):
    """查看或修改 MediLens 配置"""
    # 模拟配置文件路径
    config_path = Path.home() / ".medilens" / "config.json"
    
    # 加载现有配置
    current_config = {}
    if config_path.exists():
        try:
            current_config = json.loads(config_path.read_text("utf-8"))
        except (json.JSONDecodeError, OSError):
            current_config = {}

    if set:
        # 设置配置项
        if "=" not in set:
            console.print("[bold red]错误: 格式错误，请使用 KEY=VALUE 格式[/]")
            raise typer.Exit(code=1)
        key, value = set.split("=", 1)
        # 尝试转换数值类型
        if value.isdigit():
            value = int(value)
        elif value.replace(".", "", 1).isdigit():
            value = float(value)
        elif value.lower() in ("true", "false"):
            value = value.lower() == "true"
        current_config[key] = value
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(json.dumps(current_config, ensure_ascii=False, indent=2), encoding="utf-8")
        console.print(f"[green]已设置 {key} = {value}[/]")

    if show or not set:
        if json_output:
            _print_json(current_config)
            return

        if not current_config:
            console.print("[yellow]当前无配置项，使用 --set KEY=VALUE 添加配置[/]")
            return

        table = Table(title="MediLens 配置", box=box.ROUNDED, header_style="bold cyan")
        table.add_column("键", style="white")
        table.add_column("值", style="yellow")
        for key, value in current_config.items():
            table.add_row(key, str(value))
        console.print(table)


@app.callback()
def main_callback():
    """
    MediLens (医镜) - 智能医疗文本分析命令行工具
    
    提供医疗文本分析、PHI检测、文本分类等功能的命令行界面。
    """
    pass


if __name__ == "__main__":
    app()
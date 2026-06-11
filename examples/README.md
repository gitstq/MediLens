# MediLens 快速上手示例

MediLens 是一个基于 GLM 大模型的医疗文本智能分析工具，支持实体抽取、PHI（个人健康信息）检测和文本分类等功能。

## 安装

```bash
# 安装全部依赖
pip install -e ".[all]"

# 或仅安装核心依赖
pip install -e .
```

## 配置

复制环境变量模板并填写 API Key：

```bash
cp .env.example .env
# 编辑 .env 文件，填入你的 GLM_API_KEY
```

## 基础用法

### 1. 初始化分析器

```python
from medilens import Analyzer

# 使用环境变量中的配置初始化
analyzer = Analyzer()

# 或手动指定参数
analyzer = Analyzer(
    api_key="your_zhipuai_api_key_here",
    model="GLM-5.1",
    temperature=0.1,
    max_tokens=4096
)
```

### 2. 实体抽取

```python
text = "患者张伟，男，35岁，因上腹部疼痛一周前来就诊。"

result = analyzer.extract_entities(text)
print(result)
# 输出: 抽取到的医疗实体列表，包括症状、疾病、药物等
```

### 3. PHI 检测

```python
text = "患者姓名：李娜，身份证号：110101199001011234，联系电话：13800138000"

result = analyzer.detect_phi(text)
print(result)
# 输出: 检测到的 PHI 信息列表，包含类型、位置和脱敏建议
```

### 4. 文本分类

```python
text = "患者因持续性咳嗽伴发热三天，体温最高达38.5℃，门诊以'社区获得性肺炎'收入院。"

result = analyzer.classify(text)
print(result)
# 输出: 分类结果，包括科室、疾病类别和置信度
```

### 5. 命令行使用

```bash
# 分析医疗文本
medilens analyze "患者因持续性头痛伴恶心呕吐三天入院"

# 检测 PHI 信息
medilens phi-detect "患者姓名：张三，年龄：45岁，联系电话：13912345678"

# 从文件读取并分析
medilens analyze -f input.txt -o output.json
```

## 进阶用法

### 批量处理

```python
from medilens import Analyzer
import json

analyzer = Analyzer()

texts = [
    "患者王五，因心慌气短半年，加重一周入院。",
    "患者赵六，糖尿病史10年，血糖控制不佳。",
    "患者孙七，因交通事故致左股骨骨折。"
]

results = []
for text in texts:
    entities = analyzer.extract_entities(text)
    results.append({"text": text, "entities": entities})

with open("batch_results.json", "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
```

### 流水线分析

```python
# 一次性完成实体抽取和 PHI 检测
text = "患者陈八，男，68岁，病历号：2024-0897，诊断：2型糖尿病。"

pipeline_result = analyzer.pipeline(text)
print(pipeline_result["entities"])   # 实体抽取结果
print(pipeline_result["phi"])        # PHI 检测结果
print(pipeline_result["classification"])  # 分类结果
```

## 常见问题

**Q: 如何获取 GLM API Key？**
A: 请访问 [智谱AI开放平台](https://open.bigmodel.cn/) 注册并创建 API Key。

**Q: 支持哪些 GLM 模型？**
A: 推荐使用 `GLM-5.1` 模型以获取最佳效果。也支持 `GLM-4-Plus`、`GLM-4-Air` 等模型。

**Q: 如何处理长文本？**
A: 可通过设置 `GLM_MAX_TOKENS` 调整最大 Token 数，默认为 4096。超长文本会自动进行分块处理。
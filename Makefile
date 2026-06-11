.PHONY: install install-dev dev clean test build lint

# 安装全部依赖
install:
	pip install -e ".[all]"

# 安装开发依赖
install-dev:
	pip install -e ".[dev]"

# 启动开发服务器
dev:
	uvicorn medilens.app:app --host 0.0.0.0 --port 8000 --reload

# 清除缓存文件
clean:
	rm -rf __pycache__/
	rm -rf .pytest_cache/
	rm -rf *.egg-info/
	rm -rf dist/
	rm -rf build/
	rm -rf .coverage
	rm -rf htmlcov/
	rm -rf outputs/
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete

# 运行测试
test:
	python -m pytest tests/ -v --cov=medilens

# 构建分发包
build:
	python -m build

# 代码检查
lint:
	python -m ruff check medilens/
	python -m mypy medilens/ --ignore-missing-imports
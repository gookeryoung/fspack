# Makefile - fspack 项目快捷命令
# 运行 `make help` 查看所有可用命令

PACKAGE := fspack
PYTEST_JOBS ?= 8  # pytest-xdist 并行进程数；Windows 默认 8 避免句柄耗尽
PYTEST_FAST := -m "not slow" -n $(PYTEST_JOBS) --dist loadfile

.PHONY: help sync preflight build b dist-check clean c test cov retest lint typecheck typecheck-ci check-fast go pre-push check doc bump patch minor major push

help: ## 显示帮助信息
	@uv run python -c "import re,sys;ms=[(m.group(1),m.group(2).strip()) for f in sys.argv[1:] for l in open(f,encoding='utf-8') if (m:=re.match(r'^([a-zA-Z][\w -]*):.*?##\s*(.*)',l))];[print(f'  {n:<14} {d}') for n,d in ms]" $(MAKEFILE_LIST)

sync: ## 安装开发依赖（含 docs / image / lint / test）
	uv sync

preflight: ## 开工检查（版本一致性 + lockfile + 工作区）
	@uv run python scripts/check_release.py
	@uv lock --check
	@git status --porcelain | head -10

build b: ## 构建分发包 (wheel + sdist)
	uv build

dist-check: ## 校验 dist 产物（版本 / py.typed / sdist 内容）
	uv run python scripts/check_release.py --dist

clean c: ## 清理构建产物与缓存
	rm -rf build/ dist/ wheels/ *.egg-info htmlcov/ .coverage .coverage.* coverage.xml docs/_build/
	rm -rf .ruff_cache/ .pyrefly_cache/ .mypy_cache/
	find src tests -type d -name __pycache__ -exec rm -rf {} +
	find src tests -type f -name "*.py[oc]" -delete

test: ## 运行快测（不含 slow；CI 矩阵另跑 e2e）
	uv run pytest $(PYTEST_FAST)

cov: ## 运行测试并生成 HTML 覆盖率报告（阈值读 pyproject）
	uv run pytest -m "not slow" --cov=fspack --cov-report=term-missing --cov-report=html -n $(PYTEST_JOBS) --dist loadfile
	@uv run python -c "print('Coverage report: htmlcov/index.html')"

retest: ## 只重跑上次失败项
	uv run pytest -m "not slow" --lf -n 0

lint: ## 代码风格检查 (ruff)
	uv run ruff check .
	uv run ruff format --check .

typecheck: ## 类型检查 (pyrefly)
	uv run pyrefly check

typecheck-ci: ## 类型检查 (pyrefly, CI 平台 linux — 捕获跨平台问题)
	uv run pyrefly check --python-platform linux

check-fast: lint typecheck ## F0 静态门禁（每轮改完立刻跑）

go: check-fast test ## F1 内环（静态 + 全量快测）

pre-push: go typecheck-ci ## F2 提交前门禁

check: lint typecheck typecheck-ci cov ## 运行全套门禁 (lint + typecheck + typecheck-ci + cov)

doc: ## 构建 Sphinx 文档
	uv run sphinx-build -b html docs docs/_build/html -W --keep-going

BUMP_PART := $(filter-out bump,$(MAKECMDGOALS))

bump: ## 版本号 bump (默认 patch，用法: make bump [minor|major])
	@uvx bump-my-version bump $(if $(BUMP_PART),$(firstword $(BUMP_PART)),patch) --tag

patch minor major:
	@:

push: ## 推送当前分支到所有远程仓库（不自动推 tag）
	@uv run python -c "import subprocess as sp; [print(f'\u63a8\u9001 {r}...',flush=True) or sp.run(['git','push',r],check=True) for r in sp.check_output(['git','remote'],text=True).split()]"

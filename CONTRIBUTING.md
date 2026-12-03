# Contributing

First off, thank you for considering contributing to fspack! It's people like you
that make fspack a better tool for everyone.

## How Can I Contribute?

### Reporting Bugs

Before creating bug reports, please check the existing issues as you might find
out that you don't need to create one. When you are creating a bug report, please
include as many details as possible:

- **Use a clear and descriptive title**
- **Describe the exact steps to reproduce**
- **Provide specific examples to demonstrate the steps**
- **Describe the behavior you observed and what behavior you expected to see**
- **Include your Python version, OS, and fspack version**

### Suggesting Enhancements

Enhancement suggestions are tracked as GitHub issues. When creating an enhancement
suggestion, please provide:

- **Use a clear and descriptive title**
- **Provide a detailed description of the suggested enhancement**
- **Explain why this enhancement would be useful**

### Pull Requests

1. Fork the repo and create your branch from `main`
2. If you've added code that should be tested, add tests
3. If you've changed APIs, update the documentation and `CHANGELOG.md`
4. Run `make pre-push` locally; CI runs the full OS × Python matrix
5. Make sure your code lints

> Using an AI coding agent? Start from [`AGENTS.md`](AGENTS.md). It is the single
execution contract (grading, gates, red lines) and role cards live in
[`.agents/skills/`](.agents/skills/).

## Development Setup

```bash
# Clone your fork
git clone https://github.com/your-username/fspack.git
cd fspack

# Install all dev dependencies (lint + test + docs + image)
uv sync

# F0: fast static gate, run after every edit (~10s)
make check-fast

# F1: fast tests (full suite, xdist, no slow/e2e builds)
make go

# F2: before commit (adds Linux-platform typecheck)
make pre-push

# F3: full local gate (coverage + cross-platform typecheck)
make check

# Build + verify wheel/sdist contents
make build && make dist-check
```

Run `make help` for all shortcuts. The full OS × Python (3.8–3.14) matrix and
real-build e2e jobs run in CI only; do not try to reproduce all of them locally.

## Code Style

- **Python**: Follow PEP 8 enforced by `ruff`
- **Type hints**: All public APIs must have type annotations
- **Chinese comments**: Use Chinese for code comments (per project convention)
- **No dead code**: Remove unused imports and variables; the codebase is regularly cleaned
- **Package `__init__.py`**: Only do import/export, no business logic

## Commit Convention

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
type(scope): description
```

Types: `feat`, `fix`, `refactor`, `docs`, `style`, `test`, `chore`, `perf`, `build`, `ci`

Examples:
- `feat: add sidebar collapse with Ctrl+B shortcut`
- `fix: resolve py3.14 parser crash from bare % in help strings`
- `refactor: split packaging/__init__ into submodules`

## Pull Request Process

1. Keep the change focused; unrelated cleanups go in a separate PR
2. Update `README.md` / `docs/` and `CHANGELOG.md` when the interface changes
3. Docs language policy: the docs site body (`docs/user/**`, `docs/dev/**`) is written in Chinese; English lives in `README.md`. Full English translation of the docs site is a separate, not-yet-scheduled task — do not mix languages page by page
4. Run `make pre-push` and ensure it is green; CI must pass with the same rules
5. PR description should reference related issues
6. Do not bypass hooks (`--no-verify`), skip tests, or relax coverage — fix the root cause

## Testing Guidelines

- **Add tests for new features**: New code without tests will not be merged
- **Edge cases**: Test boundary conditions and error paths
- **Windows-specific tests**: Path handling, registry access, MAX_PATH limits
- **Platform-independent**: Tests should use cross-platform assertions
- **Python 3.8 compatibility**: `src/` and `tests/` must stay 3.8-syntax compatible (CI matrix starts at 3.8)
- **Do not relax assertions** to make flaky tests pass — fix the root cause

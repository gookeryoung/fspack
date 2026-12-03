## Summary

<!-- Briefly describe what this PR does -->

## Related Issue

<!-- Link to the issue this PR addresses (e.g., `Closes #123` or `Refs #456`) -->
Closes #

## Changes Made

-

## How to Test

<!-- Describe how to test the changes. Include specific commands. -->

```bash
# Install dev dependencies
uv sync

# Fast local gate (lint + typecheck + full fast test suite)
make go

# Before commit
make pre-push
```

## Checklist

- [ ] Code follows project style (ruff format, pyrefly passes)
- [ ] Tests added or updated to cover changes
- [ ] `make pre-push` passes locally; CI's full OS × Python matrix is green
- [ ] Documentation and `CHANGELOG.md` updated if API / CLI / behavior changed
- [ ] No breaking changes, or breaking changes documented

## Screenshots

<!-- If there are UI changes, include screenshots here -->

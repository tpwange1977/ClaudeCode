# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Status

This is a new, empty Python project. No source code, package configuration, or tooling has been committed yet.

## Intended Tooling (from .gitignore)

The `.gitignore` is the standard Python template and includes support for multiple package managers and tools. None have been chosen yet — confirm with the user before initializing one:

- **Package managers**: `uv`, `poetry`, `pdm`, `pip/pipenv`, `pixi`
- **Linter**: `ruff` (cache entries present in `.gitignore`)
- **Test runner**: `pytest` (`.pytest_cache/` is ignored)
- **Type checkers**: `mypy`, `pytype`, `pyre`

## Repository Layout

Once source code is added, follow conventions established by whichever package manager is chosen (e.g. `src/` layout for `uv`/`poetry`, or flat layout). Update this file when those decisions are made.

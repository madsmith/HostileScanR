# HostileScanR

A GUI companion for Star Citizen's active scanning — a tray-based sibling to the
command-line `hostile-copilot-active-scanner`. This repository starts as a clean
scaffold; scanner logic will be ported in incrementally.

## Status

Early scaffold. Currently a hello-world console entry point that will grow into a
system-tray GUI application (log window, settings, screen selection).

## Requirements

- Python >= 3.12
- [uv](https://docs.astral.sh/uv/) for environment and dependency management

## Setup

```sh
uv sync
```

This creates a virtual environment in `.venv/` and installs the project (plus the
`dev` dependency group).

## Running

```sh
uv run hostile-scanner
```

Or invoke the package directly:

```sh
uv run python -m hostile_scanner
```

## Project layout

```
src/hostile_scanner/
    __init__.py          # package metadata (__version__)
    __main__.py          # `python -m hostile_scanner` entry point
    client/
        __init__.py
        main.py          # application entry point (main())
```

## Development

Run the tests:

```sh
uv run pytest
```

# Contributing Guidelines

First off, thanks for considering to contribute to this project!

These are mostly guidelines, not rules. Use your best judgment, and feel free to propose changes to this document in a pull request.

## Git hooks

We use git hooks through [pre-commit](https://pre-commit.com/) to enforce and automatically check some "rules". Please install them (`pre-commit install`) before to push any commit.

See the relevant configuration file: `.pre-commit-config.yaml`.

## Code Style

Make sure your code *roughly* follows [PEP-8](https://www.python.org/dev/peps/pep-0008/) and keeps things consistent with the rest of the code:

- docstrings: [sphinx-style](https://sphinx-rtd-tutorial.readthedocs.io/en/latest/docstrings.html#the-sphinx-docstring-format) is used to write technical documentation.
- formatting: [black](https://black.readthedocs.io/) is used to automatically format the code without debate.
- sorted imports: [isort](https://pycqa.github.io/isort/) is used to sort imports
- static analisis: [flake8](https://flake8.pycqa.org/en/latest/) is used to catch some dizziness and keep the source code healthy.

## Qt6 Compatibility

In preparation for the [transition to QGIS4](https://blog.qgis.org/2025/04/17/qgis-is-moving-to-qt6-and-launching-qgis-4-0/?utm_source=chatgpt.com), ensure to maintain [plugin compatibility with PyQt5 and PyQt6](https://github.com/qgis/QGIS/wiki/Plugin-migration-to-be-compatible-with-Qt5-and-Qt6) when adding new features or modifying existing code. Use the `qgis.PyQt` modules to import Qt classes, and test the plugin in both environments if possible.
The following command can be used to see compatibility adjustments needed for the current codebase :

```bash
cd panoramax2vector
docker run --rm -v "$(pwd):/home/pyqgisdev/workdir" ghcr.io/qgis/pyqgis4-checker:main pyqt5_to_pyqt6.py --dry_run .
```

# Contributing to MediLens

> [![PRs Welcome](https://img.shields.io/badge/PRs-Welcome-brightgreen.svg)](CONTRIBUTING.md)
> First off, thank you for considering contributing to MediLens! We welcome contributions from everyone, whether it's a bug report, feature suggestion, documentation improvement, or code contribution.

---

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [Project Structure](#project-structure)
- [Coding Standards](#coding-standards)
- [Testing Guidelines](#testing-guidelines)
- [Pull Request Process](#pull-request-process)
- [Commit Message Convention](#commit-message-convention)
- [Issue Reporting](#issue-reporting)
- [Feature Requests](#feature-requests)
- [Documentation](#documentation)
- [Release Process](#release-process)

---

## Code of Conduct

### Our Pledge

In the interest of fostering an open and welcoming environment, we as contributors and maintainers pledge to making participation in our project and our community a harassment-free experience for everyone, regardless of age, body size, disability, ethnicity, sex characteristics, gender identity and expression, level of experience, education, socio-economic status, nationality, personal appearance, race, religion, or sexual identity and orientation.

### Our Standards

Examples of behavior that contributes to creating a positive environment include:

- Using welcoming and inclusive language
- Being respectful of differing viewpoints and experiences
- Gracefully accepting constructive criticism
- Focusing on what is best for the community
- Showing empathy towards other community members

Examples of unacceptable behavior include:

- The use of sexualized language or imagery and unwelcome sexual attention or advances
- Trolling, insulting/derogatory comments, and personal or political attacks
- Public or private harassment
- Publishing others' private information without explicit permission
- Other conduct which could reasonably be considered inappropriate in a professional setting

---

## Getting Started

### Prerequisites

- **Python 3.10+** -- MediLens uses modern Python features including type hints, dataclasses, and `enum.StrEnum`
- **GLM API Key** -- Register at [Zhipu AI Open Platform](https://open.bigmodel.cn/) to obtain an API key
- **Git** -- For version control and submitting pull requests

### Quick Start for Contributors

1. Fork the repository on GitHub
2. Clone your fork locally:
   ```bash
   git clone https://github.com/your-username/MediLens.git
   cd MediLens
   ```
3. Add the upstream repository:
   ```bash
   git remote add upstream https://github.com/gitstq/MediLens.git
   ```
4. Create a branch for your changes:
   ```bash
   git checkout -b feature/your-feature-name
   ```

---

## Development Setup

### 1. Set Up Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # Linux/macOS
# or
venv\Scripts\activate  # Windows
```

### 2. Install Dependencies

```bash
# Install with all optional dependencies for development
pip install -e ".[dev,server]"

# Or use the Makefile
make install-dev
```

### 3. Configure Environment

```bash
cp .env.example .env
# Edit .env and set your GLM_API_KEY
```

### 4. Verify Installation

```bash
medilens --help
python -c "from medilens import MediLens; print('OK')"
```

---

## Project Structure

```
medilens/
├── api/                    # FastAPI web application
│   ├── __init__.py
│   └── app.py              # REST API endpoints
├── cli/                    # Command-line interface
│   ├── __init__.py
│   └── main.py             # Typer CLI commands
├── config/                 # Configuration management
│   ├── __init__.py         # Settings dataclass with env loading
├── core/                   # Core NLP engine
│   ├── __init__.py
│   ├── analyzer.py         # GLMClient - GLM API interaction
│   ├── batch.py            # BatchProcessor - concurrent processing
│   ├── classifier.py       # MedicalTextClassifier
│   ├── entity.py           # MedicalEntity data models
│   └── phi.py              # PHI detection & de-identification
├── tests/                  # Test suite
│   ├── __init__.py
│   ├── test_analyzer.py
│   └── test_cli.py
├── web/                    # Web interface assets
│   ├── assets/
│   │   └── logo.jpg
│   └── templates/
│       └── index.html
├── examples/               # Usage examples
│   └── README.md
├── .env.example            # Environment template
├── .gitignore
├── Makefile                # Common development tasks
├── pyproject.toml          # Project metadata & dependencies
└── README.md               # This file
```

---

## Coding Standards

### Python Style Guide

MediLens follows strict coding standards enforced by **Ruff** and **mypy**:

- **Line length**: Maximum 100 characters
- **Indentation**: 4 spaces (no tabs)
- **Quotes**: Double quotes for strings (`"string"`)
- **Type hints**: Required for all function signatures and public methods
- **Target Python**: 3.10+

### Ruff Linting Rules

We enable the following rule sets:
- `E` -- pycodestyle errors
- `F` -- pyflakes
- `I` -- import sorting
- `N` -- pep8-naming
- `W` -- pycodestyle warnings

### Naming Conventions

| Element       | Convention        | Example                    |
|---------------|-------------------|----------------------------|
| Module        | snake_case        | `analyzer.py`, `phi.py`    |
| Class         | PascalCase        | `GLMClient`, `MediLens`    |
| Function      | snake_case        | `detect_phi()`, `classify` |
| Variable      | snake_case        | `api_key`, `max_tokens`    |
| Constant      | UPPER_SNAKE_CASE  | `DEFAULT_MODEL`            |
| Private       | `_` prefix        | `_call_glm()`              |
| Type Variable | PascalCase        | `T`, `Settings`            |

### Docstring Format

Use Google-style docstrings for all public modules, classes, and functions:

```python
def extract_entities(text: str, *, confidence_threshold: float = 0.5) -> List[MedicalEntity]:
    """Extract medical entities from Chinese medical text.

    Args:
        text: The input Chinese medical text to analyze.
        confidence_threshold: Minimum confidence score (0.0 ~ 1.0).

    Returns:
        A list of MedicalEntity objects found in the text.

    Raises:
        ValueError: If text is empty or confidence_threshold is out of range.

    Examples:
        >>> extract_entities("患者发热38.5℃")
        [MedicalEntity(text='发热', label=SYMPTOM, ...)]
    """
```

### Running Linters

```bash
# Run Ruff linter
ruff check medilens/

# Run mypy type checker
mypy medilens/ --ignore-missing-imports

# Run all checks via Makefile
make lint
```

---

## Testing Guidelines

### Test Framework

We use **pytest** with the following plugins:
- `pytest-asyncio` -- for testing async code
- `pytest-cov` -- for coverage reporting

### Writing Tests

- All tests go in the `tests/` directory
- Test files mirror the source structure: `test_analyzer.py` tests `core/analyzer.py`
- Use descriptive test function names: `test_extract_entities_with_symptoms`
- Aim for at least 80% code coverage

### Test Examples

```python
# tests/test_analyzer.py

class TestGLMClient:
    """Test suite for GLMClient."""

    def test_init_with_valid_settings(self):
        """Should initialize successfully with valid settings."""
        settings = Settings(api_key="test-key")
        client = GLMClient(settings)
        assert client.model == "GLM-5.1"

    def test_extract_entities_empty_text(self):
        """Should handle empty text gracefully."""
        client = GLMClient(Settings(api_key="test-key"))
        result = client.extract_entities("")
        assert result["entities"] == []
```

### Running Tests

```bash
# Run all tests
python -m pytest tests/ -v

# Run with coverage
python -m pytest tests/ -v --cov=medilens

# Run specific test file
python -m pytest tests/test_analyzer.py -v

# Run via Makefile
make test
```

---

## Pull Request Process

### Step-by-Step Guide

1. **Ensure your fork is up to date:**
   ```bash
   git fetch upstream
   git rebase upstream/main
   ```

2. **Create a feature branch:**
   ```bash
   git checkout -b feature/your-feature
   ```

3. **Make your changes** following the coding standards above.

4. **Write or update tests** to cover your changes.

5. **Run the full test suite** and ensure all tests pass:
   ```bash
   make test
   ```

6. **Run linters** and fix any issues:
   ```bash
   make lint
   ```

7. **Commit your changes** using our commit message convention (see below).

8. **Push to your fork:**
   ```bash
   git push origin feature/your-feature
   ```

9. **Open a Pull Request** against the `main` branch of the upstream repository.

### PR Checklist

Before submitting, ensure:

- [ ] Code follows the project's coding standards
- [ ] All tests pass (`make test`)
- [ ] No linting errors (`make lint`)
- [ ] New code includes appropriate type hints
- [ ] New functions/classes include Google-style docstrings
- [ ] Tests cover new functionality
- [ ] CHANGELOG or relevant docs updated (if applicable)
- [ ] PR description clearly explains the changes

### PR Review Process

1. At least one maintainer review is required
2. All CI checks must pass
3. Address review feedback promptly
4. Squash commits before merging (maintainer will handle this)

---

## Commit Message Convention

We follow the **Conventional Commits** specification:

```
<type>(<scope>): <description>

[optional body]

[optional footer]
```

### Types

| Type       | Usage                                        |
|------------|----------------------------------------------|
| `feat`     | A new feature                                |
| `fix`      | A bug fix                                    |
| `docs`     | Documentation only changes                   |
| `style`    | Code style changes (formatting, etc.)        |
| `refactor` | Code change that neither fixes nor adds      |
| `test`     | Adding or correcting tests                   |
| `chore`    | Build process, tooling, dependency changes   |
| `perf`     | Performance improvement                      |
| `ci`       | CI/CD configuration changes                  |

### Scopes

| Scope      | Area                                    |
|------------|-----------------------------------------|
| `cli`      | Command-line interface                  |
| `api`      | FastAPI web API                         |
| `core`     | Core NLP engine (analyzer, classifier)  |
| `phi`      | PHI detection / de-identification       |
| `batch`    | Batch processing                        |
| `config`   | Configuration                           |
| `docs`     | Documentation / README                  |

### Examples

```
feat(core): add support for TCM entity extraction

Implement traditional Chinese medicine term recognition including
syndrome differentiation, herbal formulas, and acupuncture points.

Closes #42
```

```
fix(phi): correct ID card checksum validation for 18-digit IDs

The previous algorithm did not correctly compute the check digit
for ID numbers ending in 'X'.

Fixes #87
```

```
docs: update API reference with new classify endpoint

Add documentation for the /classify endpoint including
request/response schemas and usage examples.
```

---

## Issue Reporting

### Bug Reports

When filing a bug report, please include:

1. **Summary** -- Brief description of the issue
2. **Environment** -- Python version, OS, MediLens version
3. **Steps to Reproduce** -- Minimal, complete, and verifiable example
4. **Expected Behavior** -- What you expected to happen
5. **Actual Behavior** -- What actually happened (include error messages, tracebacks)
6. **Additional Context** -- Logs, screenshots, related issues

### Bug Report Template

```markdown
**Description:**
[Clear description of the bug]

**Environment:**
- Python version: 3.10.x
- OS: [e.g., Ubuntu 22.04, macOS 14.0]
- MediLens version: 0.1.0

**To Reproduce:**
```python
from medilens import MediLens
lens = MediLens(api_key="...")
result = lens.analyze("test text")  # This fails
```

**Expected behavior:**
[What should happen]

**Actual behavior:**
[What actually happens, including error output]

**Additional info:**
[Any other relevant information]
```

---

## Feature Requests

We welcome feature suggestions! When proposing a new feature:

1. **Check existing issues** -- Search to see if the feature has already been requested
2. **Describe the use case** -- What problem does this solve?
3. **Suggest an approach** -- How might this be implemented?
4. **Consider alternatives** -- What other solutions exist?

### Feature Request Template

```markdown
**Feature:** [Feature name]

**Problem:** [What problem does this feature solve?]

**Use Case:** [Describe who would use this and why]

**Proposed Solution:** [How might this be implemented?]

**Alternatives:** [What other approaches have you considered?]
```

---

## Documentation

### README and Guides

- Keep documentation concise and clear
- Use emoji icons consistently for visual navigation
- Include code examples for all major features
- Update both Chinese (`README.md`) and English (`README.en.md`) versions

### Docstrings

- All public APIs must have Google-style docstrings
- Include `Args`, `Returns`, `Raises`, and `Examples` sections where applicable
- Use type annotations in docstrings to complement Python type hints

### Examples

- Update `examples/README.md` when adding new features
- Keep examples runnable and self-contained
- Test examples periodically to ensure they work

---

## Release Process

### Version Numbering

We follow **Semantic Versioning** (SemVer 2.0.0):

- **MAJOR** -- Incompatible API changes
- **MINOR** -- Backward-compatible new features
- **PATCH** -- Backward-compatible bug fixes

Current version: `0.1.0` (pre-release)

### Release Checklist

1. [ ] All tests pass on `main` branch
2. [ ] Update version in `pyproject.toml` and `__init__.py`
3. [ ] Update CHANGELOG with release notes
4. [ ] Create and push a Git tag (`v0.x.x`)
5. [ ] Build distribution packages: `make build`
6. [ ] Publish to PyPI: `twine upload dist/*`
7. [ ] Create GitHub Release with release notes
8. [ ] Announce on relevant channels

---

## Additional Resources

- [Zhipu AI Open Platform](https://open.bigmodel.cn/) -- GLM API documentation
- [Python 3.10+ Documentation](https://docs.python.org/3.10/) -- Language reference
- [FastAPI Documentation](https://fastapi.tiangolo.com/) -- Web API framework
- [Typer Documentation](https://typer.tiangolo.com/) -- CLI framework
- [Rich Documentation](https://rich.readthedocs.io/) -- Terminal formatting

---

## Questions?

If you have questions about contributing, feel free to:

- Open a [Discussion](https://github.com/gitstq/MediLens/discussions) on GitHub
- Reach out to the team at team@medilens.dev

We look forward to your contributions!

---

**Thank you for helping make MediLens better!** :rocket:
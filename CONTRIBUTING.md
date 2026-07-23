# Contributing

Keep SoliDig narrow. A contribution should improve measurement accuracy, explainability, configuration, reporting, or one of the existing interfaces.

Required before a pull request:

```bash
python -m pip install -e ".[dev,mcp]"
pytest
ruff check .
```

New metrics must include:

1. a deterministic count definition;
2. one dimension and default weight;
3. a plain-language explanation;
4. a fixture and assertion;
5. a methodology update when interpretation changes.

Do not add vulnerability claims, LLM-generated judgments, source execution, package installation, or hidden scoring adjustments.

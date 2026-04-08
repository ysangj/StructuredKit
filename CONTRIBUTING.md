# Contributing to StructuredKit

Thank you for your interest in contributing. StructuredKit is a small library with a specific scope — accurate, developer-friendly modeling and computation of structured financial products. Every contribution, large or small, helps build something the industry is genuinely missing.

---

## Development Setup

```bash
git clone https://github.com/your-org/structuredkit.git
cd structuredkit

python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

pip install -e ".[market-data,parsing,dataframe]"
pip install pytest hypothesis
```

---

## Running Tests

```bash
pytest tests/ -v
```

All tests must pass before submitting a pull request. If you are adding new behavior, add tests that cover it.

---

## Code Style

Follow the patterns already established in the codebase:

- Use `Decimal` from the `decimal` module for all financial amounts and levels. Never use `float`.
- Use `datetime.date` for all dates. Never pass date strings into internal logic.
- Express percentages and levels as decimals: `0.80` means 80%, not `80`.
- Enum values are lowercase `snake_case` strings.
- Public API uses clear, verbose names — `protection_level` not `prot_lvl`, `observation_dates` not `obs_dates`.
- Every public class and method needs a docstring with `Args`, `Returns`, and at least one `Example`.

---

## Financial Accuracy Matters

This library is used to compute real economic outcomes. Any new lifecycle computation — a new coupon type, a new barrier variant, a new settlement rule — must include a test with **manually verified expected values**.

"It runs without errors" is not sufficient. The test must assert that the computed output matches a value you calculated by hand (or verified against a published term sheet or pricing model). Add a comment in the test explaining how the expected value was derived.

Example of what we expect:

```python
def test_buffer_settlement_at_30pct_loss():
    # SPX falls from 4800 to 3360, a 30% decline.
    # Buffer absorbs the first 20% (protection_level=0.80).
    # Investor loses the remaining 10% (30% - 20%) on a 1:1 basis.
    # Settlement = 1000 * (1 - 0.10) = 900.00
    # Manually verified: (3360/4800 - 1) = -0.30; loss beyond buffer = 0.10
    assert settlement_amount == Decimal("900.00")
```

---

## Submitting Changes

1. Fork the repository.
2. Create a branch from `main` with a descriptive name (e.g., `add-range-accrual-engine`, `fix-memory-coupon-carry`).
3. Make your changes, add tests, ensure `pytest tests/ -v` passes.
4. Open a pull request against `main` with a clear description of what you changed and why.

For larger changes — new product types, new engines, parser work — consider opening an issue first to discuss the approach before writing code.

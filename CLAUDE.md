# StructuredKit — Project Context for Claude Code

## What This Project Is

StructuredKit is an open-source Python library (Apache 2.0) that provides the first standardized, machine-readable data schema, lifecycle computation engine, and validation toolkit for structured financial products (market-linked notes, MLCDs, autocallable notes, buffered notes, equity-linked notes, reverse convertibles, etc.).

## Design Principles

1. **Pure Python library.** No servers, no databases, no Docker, no infrastructure. Users install via `pip install structuredkit` and import it.
2. **Pydantic v2 dataclasses** for all data models. Full type validation, JSON serialization, and JSON Schema export out of the box.
3. **Zero required external dependencies** beyond pydantic. pandas, pdfplumber, yfinance are optional extras.
4. **Data in, results out.** The library never fetches data from the internet. Users pass data in, the library computes and returns results.
5. **Human-readable errors.** Every validation message and error should be understandable by someone who knows finance but not necessarily Python internals.
6. **Tested against manually verified values.** Every lifecycle computation must have a test case where the expected result was calculated by hand.

## Project Structure

```
structuredkit/
├── CLAUDE.md                    # this file
├── pyproject.toml               # project config, dependencies, extras
├── README.md
├── LICENSE                      # Apache 2.0
├── src/
│   └── structuredkit/
│       ├── __init__.py          # public API exports
│       ├── models/
│       │   ├── __init__.py
│       │   ├── product.py       # StructuredProduct (top-level model)
│       │   ├── underlier.py     # Underlier, UnderlierComponent, UnderlierType
│       │   ├── payoff.py        # PayoffStructure, ProtectionType
│       │   ├── coupon.py        # CouponSchedule, CouponType
│       │   ├── autocall.py      # AutocallSchedule
│       │   └── enums.py         # ProductType and shared enums
│       ├── validation/
│       │   ├── __init__.py
│       │   ├── validator.py     # main Validator class
│       │   ├── consistency.py   # cross-field consistency checks
│       │   ├── completeness.py  # required field checks per product type
│       │   └── result.py        # ValidationResult, ValidationItem, Severity
│       ├── engine/
│       │   ├── __init__.py
│       │   ├── lifecycle.py     # LifecycleEngine (main entry point)
│       │   ├── coupon.py        # coupon observation logic
│       │   ├── autocall.py      # autocall evaluation logic
│       │   ├── barrier.py       # barrier breach detection
│       │   ├── settlement.py    # maturity settlement calculation
│       │   └── events.py        # LifecycleEvent, CouponObservation, AutocallResult, etc.
│       ├── parsers/
│       │   ├── __init__.py
│       │   ├── pdf_parser.py    # 424B2 PDF extraction
│       │   ├── csv_import.py    # dealer inventory CSV import
│       │   └── templates/       # issuer-specific parsing templates (JSON)
│       │       ├── goldman_sachs.json
│       │       └── morgan_stanley.json
│       └── market_data/
│           ├── __init__.py
│           └── fetcher.py       # optional yfinance convenience functions
├── examples/
│   └── products/                # example product JSON files
│       ├── buffered_note.json
│       ├── autocallable_note.json
│       ├── reverse_convertible.json
│       ├── principal_protected_note.json
│       ├── market_linked_cd.json
│       ├── worst_of_barrier_note.json
│       ├── digital_note.json
│       ├── contingent_coupon_note.json
│       ├── leveraged_buffered_note.json
│       ├── step_down_autocallable.json
│       ├── memory_coupon_note.json
│       ├── equity_linked_note.json
│       ├── range_accrual_note.json
│       ├── dual_index_basket_note.json
│       └── uncapped_buffered_note.json
└── tests/
    ├── __init__.py
    ├── test_models.py           # schema creation and serialization tests
    ├── test_validation.py       # validation logic tests
    ├── test_coupon.py           # coupon computation tests
    ├── test_autocall.py         # autocall evaluation tests
    ├── test_barrier.py          # barrier detection tests
    ├── test_settlement.py       # maturity settlement tests
    ├── test_lifecycle.py        # full lifecycle replay tests
    └── test_parsers.py          # parser tests
```

## Key Financial Concepts (for accurate implementation)

- **Buffer**: Absorbs first X% of loss. If buffer is 20% (protection_level=0.80), the investor loses nothing for the first 20% decline. Beyond that, they lose 1:1 (or leveraged).
- **Barrier (European)**: If underlier is at or above barrier at maturity, investor gets full principal back. If below, full downside exposure from initial level (not from barrier).
- **Barrier (American/continuous)**: Same as European, but checked every day. Once breached, it stays breached.
- **Contingent coupon**: Coupon pays only if underlier is at or above the coupon barrier on the observation date.
- **Memory coupon**: If coupon doesn't pay in Q1 but barrier is met in Q2, Q2 pays BOTH Q1 and Q2 coupons.
- **Autocall**: If underlier is at or above trigger on observation date, product terminates early. Investor gets principal + accumulated premiums.
- **Step-down autocall**: Trigger level decreases over time (e.g., 100% in year 1, 95% in year 2, 90% in year 3).
- **Worst-of**: All calculations based on the worst-performing underlier in a basket.
- **Levels are expressed as decimals relative to initial**: 0.80 = 80% of initial level. 1.20 = 120% of initial level.

## Style Rules

- All financial amounts use `Decimal` from the `decimal` module, never `float`
- All dates use `datetime.date`, never strings in internal logic
- All percentages/levels stored as decimals (0.80 not 80)
- Enum values are lowercase snake_case strings
- Public API uses clear, verbose names (not abbreviations): `protection_level` not `prot_lvl`
- Every public class and method has a docstring with Args, Returns, and Example

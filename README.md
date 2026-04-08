# StructuredKit

The first open-source data schema and developer toolkit for structured financial products.

![PyPI](https://img.shields.io/badge/pypi-v0.1.0-blue)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-Apache%202.0-green)
![Tests](https://img.shields.io/badge/tests-passing-brightgreen)

---

## What is this?

StructuredKit is a Python library for modeling, validating, and computing the lifecycle of structured financial products — market-linked notes, autocallable notes, reverse convertibles, buffered notes, MLCDs, and more. It provides Pydantic v2 data models with full JSON serialization and schema export, a cross-field validation engine that catches common structuring errors, and a lifecycle computation engine that replays coupon observations, autocall evaluations, barrier monitoring, and maturity settlement from historical market data.

The library has zero required dependencies beyond Pydantic. No servers, no databases, no data fetching — you pass data in, StructuredKit computes and returns results.

---

## Install

```
pip install structuredkit
```

---

## Quick Start

```python
from datetime import date
from decimal import Decimal
from structuredkit import (
    StructuredProduct, Underlier, UnderlierComponent, PayoffStructure,
    CouponSchedule, AutocallSchedule, LifecycleEngine,
    ProductType, UnderlierType, ProtectionType, CouponType,
)

product = StructuredProduct(
    issuer="Example Bank",
    product_name="S&P 500 Buffered Autocallable Note",
    product_type=ProductType.autocallable_note,
    trade_date=date(2025, 1, 15),
    issue_date=date(2025, 2, 3),
    final_valuation_date=date(2026, 7, 31),
    maturity_date=date(2026, 8, 3),
    underlier=Underlier(
        type=UnderlierType.single,
        components=[UnderlierComponent(
            reference="SPX",
            asset_class="equity_index",
            initial_level=Decimal("4800"),
        )],
    ),
    payoff=PayoffStructure(
        protection_type=ProtectionType.buffer,
        protection_level=Decimal("0.70"),
        participation_rate=Decimal("1.0"),
    ),
    coupon=CouponSchedule(
        type=CouponType.contingent,
        annualized_rate=Decimal("0.10"),
        frequency="quarterly",
        barrier=Decimal("0.70"),
        observation_dates=[date(2025, 5, 5), date(2025, 8, 4), date(2026, 7, 31)],
        payment_dates=[date(2025, 5, 7), date(2025, 8, 6), date(2026, 8, 3)],
    ),
    autocall=AutocallSchedule(
        trigger_level=Decimal("1.00"),
        observation_frequency="quarterly",
        observation_dates=[date(2025, 5, 5), date(2025, 8, 4)],
        call_premium_type="accreting",
        call_premium=Decimal("0.025"),
        first_observation=date(2025, 5, 5),
    ),
)

result = product.validate_product()
print(result.summary())

market_data = {
    "2025-05-05": {"SPX": 4950},
    "2025-08-04": {"SPX": 4820},
    "2026-07-31": {"SPX": 4600},
}
events = LifecycleEngine.full_history(product, market_data)
for event in events:
    print(event)
```

---

## Product Types

All 15 product types supported via the `ProductType` enum:

| Product Type | Enum Value |
|---|---|
| Buffered Note | `buffered_note` |
| Autocallable Note | `autocallable_note` |
| Reverse Convertible | `reverse_convertible` |
| Principal Protected Note | `principal_protected_note` |
| Market-Linked CD | `market_linked_cd` |
| Worst-of Barrier Note | `worst_of_barrier_note` |
| Digital Note | `digital_note` |
| Contingent Coupon Note | `contingent_coupon_note` |
| Leveraged Buffered Note | `leveraged_buffered_note` |
| Step-Down Autocallable | `step_down_autocallable` |
| Memory Coupon Note | `memory_coupon_note` |
| Equity-Linked Note | `equity_linked_note` |
| Range Accrual Note | `range_accrual_note` |
| Dual Index Basket Note | `dual_index_basket_note` |
| Uncapped Buffered Note | `uncapped_buffered_note` |

---

## Lifecycle Engine

`LifecycleEngine.full_history()` processes all observation dates in chronological order, emitting a list of `LifecycleEvent` objects covering issuance, coupon observations, autocall evaluations, and maturity settlement.

```python
from structuredkit import LifecycleEngine

# market_data: dict of {date_string: {underlier_reference: price}}
market_data = {
    "2025-05-05": {"SPX": 4950},   # above autocall trigger — autocall fires
    "2025-08-04": {"SPX": 4820},
    "2026-07-31": {"SPX": 4600},
}

events = LifecycleEngine.full_history(product, market_data)
for event in events:
    print(event)
```

Market data can also be passed as a `dict[date, dict]`, a list of `(date, dict)` tuples, or a pandas `DataFrame` with a `DatetimeIndex` and column names matching underlier references.

---

## Validation

The validation engine runs cross-field consistency checks and product-type-specific completeness checks. Call `.validate_product()` on any `StructuredProduct` instance:

```python
from datetime import date
from decimal import Decimal
from structuredkit import StructuredProduct, Underlier, UnderlierComponent, PayoffStructure, ProductType, UnderlierType, ProtectionType

bad_product = StructuredProduct(
    issuer="Example Bank",
    product_name="Broken Note",
    product_type=ProductType.buffered_note,
    trade_date=date(2025, 1, 15),
    issue_date=date(2025, 2, 3),
    final_valuation_date=date(2026, 7, 31),
    maturity_date=date(2025, 1, 1),   # maturity before issue — invalid
    underlier=Underlier(
        type=UnderlierType.single,
        components=[UnderlierComponent(
            reference="SPX",
            asset_class="equity_index",
            initial_level=Decimal("4800"),
        )],
    ),
    payoff=PayoffStructure(
        protection_type=ProtectionType.buffer,
        protection_level=Decimal("0.80"),
    ),
)

result = bad_product.validate_product()
print(result.summary())
# Validation failed
#   ERROR [maturity_date]: maturity_date must be after issue_date
```

`result.valid` is `True` only when there are zero errors. Warnings and info messages are also available via `result.warnings` and `result.info`.

---

## Parsing (coming soon)

424B2 PDF parsing — extracting structured product terms directly from offering documents — is on the roadmap for v0.3. Contributions in this area are especially welcome.

---

## How is this different from FINOS CDM?

FINOS CDM (Common Domain Model) is institutional post-trade infrastructure defined in a custom DSL called Rosetta, targeting clearing houses, custodians, and settlement systems. StructuredKit is developer-friendly product-level modeling in Python, designed for quants, fintech developers, and structured product desks who need a Python-native way to define, validate, and compute structured notes. CDM operates at the trade lifecycle and settlement layer; StructuredKit operates at the product terms and economics layer. The two are complementary — CDM handles what happens after the trade is done, StructuredKit handles modeling and computing the product itself. A future integration could use StructuredKit to define product economics and CDM to represent the resulting trade obligations.

---

## Multi-language support

StructuredKit exports full JSON Schema via Pydantic's `model_json_schema()`, making it straightforward to generate type definitions in other languages. This enables type generation for TypeScript (via `json-schema-to-typescript`), Go (via `quicktype`), Java (via `jsonschema2pojo`), and more. One schema definition, many language targets.

```python
import json
from structuredkit import StructuredProduct

schema = StructuredProduct.model_json_schema()
print(json.dumps(schema, indent=2))
```

---

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, code style guidelines, and how to submit changes. Whether you're fixing a bug, adding a product type, or building out the PDF parser — we'd love your help.

---

## License

Apache 2.0. See [LICENSE](LICENSE).

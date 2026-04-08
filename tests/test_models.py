"""Round-trip serialization tests for StructuredProduct."""

import os
import json
from decimal import Decimal
from structuredkit import StructuredProduct

PRODUCTS_DIR = os.path.join(os.path.dirname(__file__), "..", "examples", "products")


def test_roundtrip_all_products():
    """All 15 example products survive JSON round-trip."""
    product_files = sorted(f for f in os.listdir(PRODUCTS_DIR) if f.endswith(".json"))
    assert len(product_files) == 15, f"Expected 15 products, found {len(product_files)}"

    for filename in product_files:
        filepath = os.path.join(PRODUCTS_DIR, filename)
        original = StructuredProduct.from_json(filepath)
        json_str = original.to_json_string()
        restored = StructuredProduct.from_json_string(json_str)

        assert original.product_id == restored.product_id, f"{filename}: product_id mismatch"
        assert original.issuer == restored.issuer, f"{filename}: issuer mismatch"
        assert original.product_type == restored.product_type, f"{filename}: product_type mismatch"
        assert original.denomination == restored.denomination, f"{filename}: denomination mismatch"
        assert original.issue_date == restored.issue_date, f"{filename}: issue_date mismatch"
        assert original.maturity_date == restored.maturity_date, f"{filename}: maturity_date mismatch"
        assert len(original.underlier.components) == len(restored.underlier.components), \
            f"{filename}: components count mismatch"
        assert original.payoff.protection_type == restored.payoff.protection_type, \
            f"{filename}: protection_type mismatch"


def test_from_dict_roundtrip():
    """StructuredProduct.from_dict() works correctly."""
    filepath = os.path.join(PRODUCTS_DIR, "buffered_note.json")
    original = StructuredProduct.from_json(filepath)
    d = json.loads(original.to_json_string())
    restored = StructuredProduct.from_dict(d)
    assert original.product_id == restored.product_id
    assert original.product_type == restored.product_type


def test_to_json_file(tmp_path):
    """to_json() writes a valid JSON file."""
    filepath = os.path.join(PRODUCTS_DIR, "buffered_note.json")
    product = StructuredProduct.from_json(filepath)
    out_path = str(tmp_path / "out.json")
    product.to_json(out_path)
    restored = StructuredProduct.from_json(out_path)
    assert product.product_id == restored.product_id


def test_json_schema_export():
    """model_json_schema() returns a valid schema dict."""
    schema = StructuredProduct.model_json_schema()
    assert "properties" in schema
    assert "title" in schema
    # Key fields present in schema
    assert "issuer" in schema["properties"]
    assert "product_type" in schema["properties"]

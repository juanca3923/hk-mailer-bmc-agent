"""Type aliases for arbitrary JSON structures.

Use JsonDict instead of dict[str, Any] for data whose structure is not
known at compile time (JSONB columns, event payloads, etc.).
The resulting type is stricter: values are read as `object` and
require isinstance() or cast() to be used, instead of silencing the type checker.
"""

from __future__ import annotations

# Type for JSON dicts of arbitrary structure (e.g. JSONB, event payloads).
JsonDict = dict[str, object]

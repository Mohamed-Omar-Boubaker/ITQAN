# Frontend types

`types/` defines client-side representations for API DTOs and reusable domain values. Keep types aligned to the Java API and validation responses. Avoid widening a field to `any` merely to make an unverified engine result render.

The metric/result types determine what can appear in charts and exports; unknown or unmeasured values should remain absent/explicitly unavailable. See [API conventions](../../../docs/api/README.md) and [honest metric rules](../../../docs/testing/generation-evaluation.md).

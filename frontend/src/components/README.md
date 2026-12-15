# Shared UI components

Components provide reusable layout, model/job visual elements, forms, charts, and evaluation views. Route-specific data loading belongs to `features/`; purely presentational components receive typed props and do not own domain state or API calls unless they are explicitly documented as feature-level data components.

Evaluation charts must render measured data only, preserve units/sample context, and show unavailable metrics explicitly. See the [UI use case](../../../docs/architecture/use-cases.md#1-react-user-interface) and [evaluation guide](../../../docs/testing/generation-evaluation.md).

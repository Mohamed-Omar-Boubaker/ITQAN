# Frontend source organization

`src/` separates route composition, feature pages, shared presentation, API access, reusable state, types, assets, and styles. Keep product flows in `features/`, shared visual primitives in `components/`, and HTTP serialization in `services/`. Screens should call Java services and render returned state; they must not perform model inference, direct filesystem access, or call the private Python service.

See [`frontend/README.md`](../../README.md#react-frontend) for setup and [`docs/architecture/use-cases.md`](../../docs/architecture/use-cases.md#1-react-user-interface) for the UI use case model. The feature route list is in `app/router.tsx`.

# Application shell and routing

`app/` configures the React application, router, global providers, and shell/navigation. Lazy route components are declared in `router.tsx`; saved pages such as `/jobs/:id` must work on direct navigation, so the production backend forwards client routes to `index.html`.

The route tree is a presentation concern; its loaders/pages call Java through `services/`. See [the frontend use case](../../../docs/architecture/use-cases.md#1-react-user-interface) and [SPA hosting overview](../../../docs/architecture/overview.md).

# `config` — Spring wiring and request guards

Contains application property binding, async configuration, web routing, and local-origin/security filters. `WebConfig` serves the React SPA for client-side routes while leaving API and static asset routes to their normal handlers. Service binds and internal engine credentials are configured outside source.

See [the architecture boundary](../../../../../../../docs/architecture/overview.md#trust-and-responsibility-boundaries) and [security guide](../../../../../../../docs/architecture/security.md). Only bind local services to loopback by default.

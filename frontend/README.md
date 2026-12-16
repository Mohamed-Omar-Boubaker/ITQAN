# React frontend

The frontend is the local user's presentation layer. It is React 19 and strict TypeScript, built with Vite and styled with Tailwind utilities. React Router lazy-loads screens; TanStack Query manages server state; a typed Axios client calls only Java `/api/v1` routes; SSE and polling provide job updates. ECharts renders measured evaluation/benchmark comparisons. The production build is copied into Spring Boot static resources and served alongside the API on `127.0.0.1:8080`. During development, Vite runs on port `8080` and proxies API requests to the Spring `dev` profile on port `8081`.

## User-facing use cases

See the [frontend use case diagram](../docs/architecture/use-cases.md#1-react-user-interface). It maps a local operator to model inspection, validation, asynchronous jobs, dashboards, comparison/export, Hub import, and Ollama workflows. For backend interactions, use [the system architecture](../docs/architecture/overview.md).

## Source map

| Path | Purpose |
| --- | --- |
| `src/app/` | Router, app shell, providers, navigation. |
| `src/features/` | Route-level pages for dashboard, models, imports, jobs, optimization, evaluation, benchmarks, experiments, Ollama, settings. |
| `src/components/` | Reusable visual pieces, charts, forms, status and evaluation dashboard components. |
| `src/services/` | Typed API calls to Java; no Python base URL. |
| `src/lib/` | API client, event stream, shared utilities. |
| `src/hooks/` | Reusable query/action hooks. |
| `src/types/` | API and domain types shared across UI layers. |
| `src/styles/`, `src/assets/` | Global style and static assets. |
| `src/test/` | Test setup and frontend test helpers. |

## Local commands

From this folder: `npm ci`, `npm run dev`, `npm run typecheck`, `npm run lint`, `npm test`, `npm run build`. The static frontend requires Java for real API-backed data. `src/services/benchmark.service.ts`, `evaluation.service.ts`, and `settings.service.ts` remain empty scaffolding; benchmark/evaluation requests currently use the job/analysis services. The experiments service is implemented for saved experiment CRUD. A green frontend build does not prove every backend workflow or clean-Windows acceptance.

## Presentation rules

Only display fields returned by the API/result. Unmeasured values should be visibly unavailable, and statistical intervals should retain sample context and limitations. The evaluation dashboard follows this rule for quality, latency, TTFT, throughput, memory and model size. Local API routes must remain same-origin from the packaged app.

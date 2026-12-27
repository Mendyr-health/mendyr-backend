<!-- mendyr-guide:start -->
Use the Mendyr engineering rules for this core checkout. Follow local framework and security requirements first. Identify the owner and affected clients before editing. Check the deployed backend revision and run relevant checks. Use synthetic data and keep private details out of public PRs.

Name branches category/short-task and commits and PRs type(scope): imperative summary. Keep each repo in its own Git tree. Preserve unrelated edits. Report tests and unverified behavior.

Use ../mendyr-config-portal/AGENTS.md and ../mendyr-config-portal/docs/repos/core.md when readable. Prefer newer canonical instructions. Otherwise use the embedded snapshot. Refresh with python3 scripts/sync_agent_guides.py in mendyr-config-portal.

# Core API · main 07bca46

## Architecture and tech stack

The main branch groups the HTTP API, domain services, persistence and background jobs in one Python project. Compose runs the API, worker and scheduler as separate processes. The versions below are dependency lower bounds from pyproject.toml or image tags from docker-compose.yml. Consult uv.lock for exact Python resolutions.

| Layer | Technologies | How to trace it |
|---|---|---|
| HTTP | Python ≥3.11, FastAPI ≥0.115, Uvicorn ≥0.32, Gunicorn ≥23 | app/main.py constructs the ASGI app and lifespan. Check CORS, trusted hosts, request context and response wrapping before altering a global response. |
| Validation | Pydantic ≥2.9 and pydantic-settings ≥2.6 | app/core/config.py loads settings. Compare request and response schemas with the actual OpenAPI for the deployed branch. |
| Persistence | PostgreSQL 16 with PostGIS 3.4 in Compose, SQLAlchemy asyncio ≥2.0.35, asyncpg, psycopg and Alembic | app/db/session.py supplies sessions. Inspect models and repositories for constraints and relationships. Check spatial types, coordinates and distance units when changing matching. |
| Background work | Redis 7 Alpine, Celery ≥5.4 | app/workers/celery_app.py reads broker and result backend settings. Beat schedules jobs and workers execute them. Confirm the configured broker and result store independently. |
| Identity and protection | PyJWT, Passlib/bcrypt, Argon2, cryptography and SlowAPI | Trace app/core/security.py, rate_limit.py, permissions.py and the actual service call. A listed hashing library alone does not identify the active algorithm. |
| External systems | HTTPX, boto3, Razorpay SDK, maps, SMS and push adapters | app/integrations contains the provider boundaries. Use fakes for delivery, object storage and payment calls when testing locally. |
| Diagnostics | structlog, Sentry SDK and Prometheus FastAPI Instrumentator | Correlate request context with worker logs. app/main.py exposes /metrics. Avoid putting personal data into metric labels or trace samples. |

### Transaction and process boundaries

A request enters middleware, then route dependencies resolve the user and database session. The handler validates input, calls a service and returns a schema. ResponseEnvelopeMiddleware can change the final JSON viewed by clients. Compare both the handler return and the actual HTTP response when diagnosing nested data.

The session dependency commits on successful completion and rolls back on failure. Inspect explicit service commits and flushes before moving a write. A task sent before a transaction commits may read stale data. Check visibility from a separate session and test a rollback with a mocked external provider. Database rollback cannot undo an already delivered notification or payment.

For a scheduled task that never runs, check the beat schedule, task registration, broker connectivity, worker consumption and final database effect in order. For duplicate delivery, replay the same synthetic event and verify the business effect occurs only once. Keep API and worker versions compatible while jobs remain queued.

## Feature entry points

Local Mendyr-Backend tracks main. Remote HEAD at inspection was 1nov (7d3cc34). Use git log --left-right --oneline main...origin/1nov to compare. Android FCM work appears on 1nov. Confirm the intended base before implementing it again.

Read ARCHITECTURE.md, SETUP.md and app/main.py. Trace app/api/v1/api.py → endpoints/<resource>.py and deps.py → app/schemas → app/services → app/repositories and app/models. Check app/db and alembic for constraints and migrations. Keep authorization server-side.

- auth and users handle identity. Check role boundaries, refresh and revoked sessions across three clients.
- services, offers and configs expose catalogue and runtime settings. Trace pricing_service and matching_service before changing booking totals or eligibility.
- bookings and visits cover scheduling and fulfillment. Test concurrent acceptance, invalid transitions and cancellation. Follow payments and webhooks into razorpay_client.py and wallet/payout services for settlement.
- professionals, reviews, addresses, support and query_info own distinct resources. Check admin routes for operator-only views. Trace storage_service to s3_client and notification_service to app/workers/tasks and integrations/push. On origin/1nov inspect NOTIFICATIONS.md and ROLES.md for branch-specific behavior.

Use SETUP.md, make install, make dev, make worker and make beat against local services only. Run uv run ruff check app/ and make test with a test database. Review migration compatibility and worker retries. Inspect .github/workflows before release: user deletion, seeding and migration repair are privileged operations.

## Locate a handler and its tests

Use the [method and handler index](routes.md) before creating an endpoint. Check `app/main.py` for the extra /api auth mount and `app/api/v1/api.py` for registration. A new Python module alone does not expose a route. Follow `app/api/v1/deps.py` and `app/core/permissions.py` for identity and roles. Check ownership as well as role by requesting another synthetic user’s resource.

| Change | Trace from app/api/v1/endpoints | Regression to cover |
|---|---|---|
| Patient quote or booking | bookings.py → schemas/booking.py → services/booking_service.py quote, create_booking and transition_status → repositories/booking_repo.py | Compare quote and persisted total for the same coupon. Check an address owned by another account, a repeated cancel and invalid transitions. |
| Session renewal | auth.py → services/auth_service.py login, _issue_pair, refresh and logout | Test an expired access token, rejected refresh and logout. Verify the response shape expected by each caller. |
| App defaults | On 1nov follow configs.py → services/config_service.py and core/config_registry.py | Compare registry, by-key write and /configs/app/active. Check the default, override, disabled value and reset. Inspect main separately for basic CRUD. |
| Operator reporting | query_info.py → services/query_info_service.py → run_query_info route in query_info.py | Verify page boundaries, authorized roles and output columns against console queryInfoApi. |
| Delayed booking work | workers/celery_app.py → workers/tasks/matching.py, reminders.py, notifications.py or payouts.py | Simulate redelivery and stale state after cancellation. Check that retries cannot charge or notify twice. |

### Before porting a missing endpoint

Run these in the backend. The comparison reads remote tracking refs without switching branches.

```sh
git fetch origin
git diff origin/main origin/1nov -- app/api/v1/endpoints/bookings.py
git show origin/1nov:app/core/config_registry.py
uv run pytest tests/unit/test_pricing_service.py tests/integration/test_health.py
```

At this snapshot main has pricing and health tests. Neither exercises the full booking lifecycle. Add focused coverage for the transition or request you change. Inspect the migration chain under alembic for schema changes. Include a compatibility plan for existing rows, older app versions and queued tasks.

## Naming examples

Follow `endpoints/bookings.py` for plural resource modules, `services/booking_service.py` for a domain service and `repositories/booking_repo.py` for persistence. Use `BookingService`, `create_booking`, `BookingCreateIn` and `BookingRead` for the class, method, input and output. Preserve `booking_id` in path parameters. Name a new test `test_cancel_rejects_unowned_booking` in `tests/unit/test_booking_service.py` if it exercises the isolated service. Use a descriptive migration slug such as `add_booking_cancel_reason` with the generated Alembic revision ID.

| Artifact | Example |
|---|---|
| Branch | `fix/reject-unowned-booking` |
| Commit | `test(bookings): cover cancellation by another patient` |
| PR title | `fix(bookings): enforce ownership before cancellation` |

## Where to start

| Guide | Local checkout | Responsibility and architecture |
|---|---|---|
| [Web](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/web.md) | mendyr-frontend | Next.js App Router, React, TypeScript, Tailwind. Public website, forms, role dashboards. |
| [Core](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/core.md) | Mendyr-Backend | GitHub mendyr-backend. FastAPI, Pydantic, SQLAlchemy, Alembic, Celery. Business rules and persisted state. |
| [Mobile](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/mobile.md) | mendyr-mobilev1 | Expo Router, React Native, TypeScript. Patient and professional device flows. |
| [Console](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/console.md) | mendyr-config-portal | Next.js, TypeScript, Tailwind. Operator tools and configuration. |
| [Assessment](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/assessment.md) | Restricted access | Document assessment and review handoff. |

## Architecture at a glance

| Guide | Execution model | State and integration boundary |
|---|---|---|
| [Website](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/web.md#architecture-and-tech-stack) | Next.js static export served by Vercel | Redux and browser fetch. Inspect direct calls and RTK Query separately. |
| [Console](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/console.md#architecture-and-tech-stack) | Next.js App Router and protected browser views | Per-tab bearer session, URL filters and resource hooks |
| [Mobile](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/mobile.md#architecture-and-tech-stack) | Expo Router on native devices and web | React Query cache and platform-specific token storage |
| [Core](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/core.md#architecture-and-tech-stack) | FastAPI processes plus Celery worker and scheduler | PostgreSQL/PostGIS, Redis and external providers |
| [Assessment](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/assessment.md#architecture-and-tech-stack) | Restricted Python API | Confirm the authorized contract before assuming a connection to core |

For a shared change, identify which process owns the value, when it is computed and which clients cache it. For example, a catalogue update can reach the mobile API immediately while a static web service page still needs a new export. Dependency versions in the guides describe inspected files. Check the current lockfile or manifest before selecting an API.

## Before editing across repositories

Use the [API handler index](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/routes.md) to match a request to its Python handler on each backend branch. Check the deployed revision before choosing a base. A branch comparison cannot identify the running version.

| Client | Origin variable | Path handling |
|---|---|---|
| Website | NEXT_PUBLIC_API_URL | apiFetch receives the whole path, including /api/auth or /api/v1 |
| Console | NEXT_PUBLIC_API_BASE_URL | request adds /api/v1 |
| Mobile | EXPO_PUBLIC_API_URL | api adds /api/v1. Use a reachable host on physical devices. |

### Example: a professional cannot accept a booking

1. In mobile src/app/pro.tsx capture the request ID, HTTP method and status with synthetic data. Compare the open queue and assigned list.
2. In core check POST /bookings/{booking_id}/accept on the deployed branch. Inspect permissions and concurrent assignment before editing UI state.
3. Compare patient.tsx detail and console bookings after refresh. If the server already returns the right state, narrow the edit to the stale client.
4. In the PR list each repo inspected, the observed failure, the smallest change, verification results and any deployment dependency.

### Find the owner quickly

From the parent directory, run these read-only searches. Use git grep for tracked code so local build artifacts and environment files stay out of results.

```sh
git -C mendyr-config-portal grep -n registryApi -- src
git -C Mendyr-Backend grep -n '/registry' origin/1nov -- app/api
git -C mendyr-mobilev1 grep -n 'professional/requests' -- src
git -C mendyr-frontend grep -n 'apiFetch(' -- src/app
```

To refresh the index, fetch origin in Mendyr-Backend, then run `python3 scripts/api_map.py` in mendyr-config-portal with both checkouts side by side. Review added and removed routes against router registration before committing. Keep new private endpoints out of public documentation.

## Change routing

Start with the surface the user names. Follow its actual request to the registered route, schema, service and storage. Search each consumer for the path and field before deciding scope. Record reviewed repos even when no edits are needed.

| Request | Start | Check alongside it |
|---|---|---|
| SEO, founders, public navigation | Web public routes | Static content stays local. For forms verify handler, validation, submission and errors. |
| Login, refresh, roles | Core auth and dependencies | Web, mobile, console session storage, expiry, role gates and logout |
| Booking cancellation or status | Core bookings, visits and notification service | Patient and professional views, console bookings, payment/refund consequences and push destinations |
| Prices, offers, service availability | Core catalog, pricing and configs | Console catalogue and configs, mobile checkout, web service copy. Compare displayed and charged units. |
| Professional approval | Core professionals and console verification | Mobile professional state, notifications, web nurse onboarding. Trace actual assessment calls before assuming integration. |
| OCR, score weights, report format | Assessment | Check consumers of the result and manual review thresholds. Keep approval policy separate from extraction. |
| Push delivery | Core push integration and worker | Mobile registration, permissions, foreground handling and tap route |
| Revenue, wallet or refunds | Core payments, wallet, payouts and webhooks | Console metrics, mobile receipts, web consumers. Test retries and duplicate events. |

## Working agreement

Local rules and existing contracts take precedence. The following are proposed defaults where a repo has no rule. Branch history varies.

1. Run git status -sb, git remote show origin and git log -5 --oneline per checkout. Verify the PR base and deployed branch separately. Backend main and 1nov diverge. Never combine them automatically. Preserve unrelated work, including untracked files.
2. Choose a branch and scope using the [naming conventions](#naming-conventions). Share the task slug across companion branches.
3. Open one PR per changed repo. Link the issue and companion PRs, describe behavior, affected roles, contract examples with fake data, tests, screenshots for UI, migration order and rollback. Follow each PR template.
4. Add compatible API fields first. Test old clients, missing values and permission failures. Release server support before consumers, especially installed mobile versions. Retire old fields only after adoption. For rollback restore compatible clients before dropping server support.
5. Run the guide’s checks in each changed checkout. Report what ran, failures and untested paths. Use synthetic records. Never copy secrets, real patient documents or private service internals into public PRs. Do not run production workflows as tests.

## Naming conventions

These defaults apply when a repository has no more specific rule. Examples in the guides illustrate proposed changes. Check existing identifiers before adding new ones.

### Branches

Use `<category>/<short-kebab-case-task>`. Name the action and its object. For example, use `fix/refresh-booking-status` in both clients when fixing the same stale status. Use the category appropriate to each repo even if a companion change has a different type.

| Branch category | Commit or PR type | Example branch |
|---|---|---|
| feature | feat | `feature/add-booking-filters` |
| fix or existing bugfix | fix | `fix/handle-expired-session` |
| architecture | refactor for a behavior-preserving change | `architecture/extract-api-client` |
| tech-debt or chore | test, chore, build or ci | `chore/test-booking-retries` |
| docs | docs | `docs/map-config-readers` |

### Commit messages and PR titles

Use **`type(scope): imperative summary`** for both. Use a lowercase type, a short lowercase feature scope such as `auth`, `app-config` or `bookings`, and a verb describing the change. Omit the trailing period. Use `perf` for performance improvements and `style` for formatting-only work. Put issue links and lengthy context in the body unless local rules require a title prefix.

- One commit describes one reviewable change. For example, `test(bookings): cover duplicate acceptance`.
- The PR title describes the overall result. For example, `fix(bookings): prevent two professionals from accepting the same booking`. Use the same title for a squash commit if appropriate.
- For an incompatible contract change, use `feat(bookings)!: require a cancellation reason` and add a `BREAKING CHANGE:` footer explaining migration and deployment order. Check older mobile versions before removing compatibility.
- Replace vague titles such as `fix: changes` with a specific action such as `fix(auth): clear cached bookings on logout`. Mark drafts in GitHub. Keep branch names and titles free of personal data.

### Code and contract names

Use PascalCase for components, types and Python classes. Use camelCase for TypeScript functions and variables, use-prefixed hooks, snake_case for Python functions and modules, and UPPER_SNAKE_CASE for environment keys. Match existing filenames in the target directory. Name booleans by the question they answer, such as `isActive`, `hasAccess` or `canWrite`. Include units in ambiguous names, such as `timeoutMs` or `amount_paise`.

Keep route segments, JSON keys, config keys, database columns and query keys stable. Translate wire names at a deliberate boundary, for example `booking_id` to `bookingId` in a client adapter. Search readers and writers before renaming a shared identifier.

See examples for [web](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/web.md#naming-examples), [console](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/console.md#naming-examples), [mobile](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/mobile.md#naming-examples), [core](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/core.md#naming-examples) and [assessment](https://github.com/Mendyr-health/mendyr-config-portal/blob/main/docs/repos/assessment.md#naming-examples).

## Keeping this useful

When adding a feature, update its guide with entry point, data owner, callers, test and failure cases. Recheck paths after moves. Compare git rev-parse --short HEAD to each guide’s baseline. Use git diff <baseline> HEAD --stat inside that repo. Check remote branches before assuming a feature is absent.

When a feature changes ownership, update this map and link the guide PR from the implementation PR. Keep private implementation notes in the restricted checkout.
<!-- mendyr-guide:end -->

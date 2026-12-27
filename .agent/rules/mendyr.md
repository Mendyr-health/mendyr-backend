---
trigger: always_on
---
<!-- mendyr-guide:start -->
Use the Mendyr engineering rules for this core checkout. Follow local framework and security requirements first. Identify the owner and affected clients before editing. Check the deployed backend revision and run relevant checks. Use synthetic data and keep private details out of public PRs.

Name branches category/short-task and commits and PRs type(scope): imperative summary. Keep each repo in its own Git tree. Preserve unrelated edits. Report tests and unverified behavior.

Read the root AGENTS.md for the full map and feature guidance. The canonical sources are mendyr-config-portal/AGENTS.md and mendyr-config-portal/docs/repos/core.md. When accessible, prefer the current sources over an older snapshot. To refresh, run python3 scripts/sync_agent_guides.py from the portal checkout.

# Core API · main 07bca46

Local Mendyr-Backend tracks main. Remote HEAD at inspection was 1nov (7d3cc34). Use git log --left-right --oneline main...origin/1nov to compare. Android FCM work appears on 1nov. Confirm the intended base before implementing it again.

Read ARCHITECTURE.md, SETUP.md and app/main.py. Trace app/api/v1/api.py → endpoints/<resource>.py and deps.py → app/schemas → app/services → app/repositories and app/models. Check app/db and alembic for constraints and migrations. Keep authorization server-side.

- auth and users handle identity. Check role boundaries, refresh and revoked sessions across three clients.
- services, offers and configs expose catalogue and runtime settings. Trace pricing_service and matching_service before changing booking totals or eligibility.
- bookings and visits cover scheduling and fulfillment. Test concurrent acceptance, invalid transitions and cancellation. Follow payments and webhooks into razorpay_client.py and wallet/payout services for settlement.
- professionals, reviews, addresses, support and query_info own distinct resources. Check admin routes for operator-only views. Trace storage_service to s3_client and notification_service to app/workers/tasks and integrations/push. On origin/1nov inspect NOTIFICATIONS.md and ROLES.md for branch-specific behavior.

Use SETUP.md, make install, make dev, make worker and make beat against local services only. Run uv run ruff check app/ and make test with a test database. Review migration compatibility and worker retries. Inspect .github/workflows before release: user deletion, seeding and migration repair are privileged operations.
<!-- mendyr-guide:end -->

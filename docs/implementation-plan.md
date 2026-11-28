# DevPilot AI implementation plan

## Current progress (2026-11-21)

- **Phase 1 — Foundation: delivered and verified.** Registration/login, SQL Server-backed API, authenticated workspace UI, Docker services, backend tests, and frontend build/test are in place.
- **Phase 2 - Repository management: in progress.** Authenticated GitHub and ZIP import, safe extraction, repository listing/deletion, language/framework/file analysis, Tree-sitter symbol/import parsing, and a Qdrant code-chunk index/search API are implemented. Qdrant search uses local hashed token vectors for ranked lexical overlap, not model-based semantic embeddings. The Qdrant index/query smoke test and authenticated search route contract test pass. A full browser import/search run against a live SQL-backed repository has not yet been exercised.
- **Phase 3–5 and most of 6–8: not started.** A read-only GitHub pull-request listing is implemented as a targeted integration slice; task orchestration, code modification, sandbox testing, PR creation, GitHub Actions reporting, and production monitoring remain outstanding.

The local Compose setup uses the supplied `.env`. Its explicit `DATABASE_URL` password differs from `MSSQL_SA_PASSWORD`, so Compose clears that override for the API and lets the SQL Server host/database/password fields construct the connection URL. The checked-in `.env` file is left untouched.

## Inspection findings

The application lives in `devpilot-ai/`, with a pre-created backend/frontend/infrastructure layout. Only backend settings and security helpers were populated; application pages, API routes, models, migrations, tests, Docker configuration and documentation were otherwise empty. A local ignored `.env` exists and is preserved. The checked-in environment example contained example credentials and a live-looking connection URL; it will be changed to safe placeholders.

## Phase 1 — Foundation

- Keep the existing modular monorepo layout and document setup and limitations.
- Configure a React/TypeScript/Vite/Tailwind application shell with route navigation, API client and authentication flow.
- Configure FastAPI, Pydantic Settings, SQLAlchemy 2, pyodbc, Alembic and SQL Server connectivity.
- Implement registration, login, authenticated current-user, and logout endpoints with Argon2 password hashes and signed tokens.
- Add SQL Server 2022, Redis and Qdrant local services with persistence and health checks.
- Add focused backend and frontend verification and run builds/checks supported by the environment.

## Phase 2 — Repository management

- Add authenticated repository records, GitHub connection/import and ZIP upload with path and archive validation.
- Detect languages/frameworks, parse source with Tree-sitter, and persist indexing status.
- Index and retrieve chunks via Qdrant; keep all provider credentials server-side.

## Phase 3 — Agentic planning and research

- Add provider-neutral LLM clients and LangGraph stateful orchestration.
- Implement repository analysis, planning, research and human approval checkpoints.
- Persist task lifecycle and agent events, with bounded retries and usage/time budgets.

## Phase 4 — Code generation and isolated execution

- Add coding agent, validated patch proposals and diff presentation.
- Execute only in isolated Docker containers with resource and network limits; never run untrusted code on the API host.

## Phase 5 — Testing and debugging

- Discover and execute repository tests in the sandbox, capture structured results, analyze failures and retry within limits.

## Phase 6 — Review and GitHub delivery

- Review code/security, require final human approval, then prepare a branch, commit and pull request through GitHub APIs.

## Phase 7 — Monitoring and analytics

- Add task streaming, structured logs, Prometheus metrics, Grafana dashboards and DB-backed usage analytics.

## Phase 8 — Hardening and deployment

- Add security, migration, API, agent, sandbox and end-to-end coverage; CI; production deployment guidance; backup and scaling procedures.

## Scope control

Implement one phase at a time, keep the app runnable, and mark integrations complete only after they exist and have been verified. GitHub/LLM credentials may be absent locally; adapters must then be clearly labeled as unavailable or local-only rather than pretending to call external services. SQL Server is the only relational database; Redis is cache/queue only and Qdrant is vector-only.




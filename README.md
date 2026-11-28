# DevPilot AI

DevPilot AI is an AI engineering workspace for repository analysis, implementation, test execution, review and human-approved GitHub delivery. Development is being delivered in phases; the current implementation establishes the web shell, authentication, SQL Server persistence and local service environment. See [the implementation plan](docs/implementation-plan.md) for the phase map.

## Phase 1 stack

- React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, Axios and Lucide.
- FastAPI, Pydantic Settings, SQLAlchemy 2, Alembic, pyodbc and Microsoft ODBC Driver 18.
- Microsoft SQL Server 2022 is the sole relational database. Redis is reserved for cache/queues; Qdrant is reserved for vector search.

## Deploy with Docker Compose

1. Copy `.env.example` to `.env` and set unique `SECRET_KEY`, `ENCRYPTION_KEY`, and `MSSQL_SA_PASSWORD` values. Set `FRONTEND_URL` and `BACKEND_URL` to the public HTTPS origin. Keep `.env` and private keys in your deployment secret store; never commit them.
2. Build and start the stack: `docker compose up --build -d`.
3. Put a TLS reverse proxy or load balancer in front of port `8080`, then open the public HTTPS URL. Nginx serves the built frontend and forwards `/api` and `/health` to the API on the internal Compose network.

The Compose file is a single-host deployment baseline. SQL Server, Redis, and Qdrant keep persistent Docker volumes. Back up those volumes and use a managed database/cache/vector service for production availability requirements. The bundled SQL Server uses a self-signed certificate, so Compose enables certificate trust for that internal connection. For an external SQL Server with a trusted certificate, set `MSSQL_TRUST_SERVER_CERTIFICATE=false`. The API container runs database bootstrap and Alembic migrations before starting.

## Local development

Prerequisites: Docker Desktop/Compose, Node 20+, Python 3.12+, and ODBC Driver 18 if running the backend outside Docker.

1. Copy `.env.example` to `.env`, set `APP_ENV=development`, and replace `SECRET_KEY`, `ENCRYPTION_KEY`, and `MSSQL_SA_PASSWORD` with unique secrets. For the host-run backend, set `MSSQL_HOST=localhost` and use local HTTP origins.
2. Start the infrastructure: `docker compose up -d sqlserver redis qdrant`.
3. Backend from `backend/`: activate a Python 3.12 environment, run `pip install -r requirements.txt`, then `python -m app.database.bootstrap`, `alembic upgrade head`, and `uvicorn app.main:app --reload`.
4. Frontend from `frontend/`: run `npm install` and `npm run dev`.
5. Open `http://localhost:5173`. API docs are available at `http://localhost:8000/docs`.

For the containerized application use `docker compose up --build`; the application is available at `http://localhost:8080`. The API container creates the configured database, waits for SQL Server readiness, applies Alembic migrations, and then starts FastAPI.

## Authentication endpoints

- `POST /api/v1/auth/register` — create an account (password length 12–128) and return a bearer token.
- `POST /api/v1/auth/login` — authenticate and return a bearer token.
- `GET /api/v1/auth/me` — return the authenticated account.
- `POST /api/v1/auth/logout` — client discards its stateless bearer token.
- `GET /health` — API liveness.

Passwords use Argon2. The browser holds access tokens in session storage; production deployments should use HTTPS and assess an HttpOnly cookie/session design alongside CSRF controls. Never expose GitHub or LLM provider keys in the browser.

## Database and verification

The configured connection uses SQL Server 2022 via `mssql+pyodbc` and ODBC Driver 18. `python -m app.database.bootstrap` creates the configured database on a fresh local server; `alembic upgrade head` applies schema revisions. There is no PostgreSQL service or dialect.

Run backend checks with `cd backend && pytest`; frontend checks with `cd frontend && npm test` and `npm run build`. Compose status is available through `docker compose ps`. Do not report checks as successful unless they were actually executed.

## Current limits

The account flow and foundation are implemented. Repository ingestion, GitHub OAuth/import, LLM-backed LangGraph workflows, sandboxed code execution, analytics, monitoring dashboards and pull request creation are later phases and are not represented as completed yet. Repository code must only execute in a restricted container, never on the API host.

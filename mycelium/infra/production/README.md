# Mycelium production runtime

This composition runs only the Mycelium API. Supabase is the external
PostgreSQL and authentication provider; Ollama is the external worker-model
provider. No local database volume or fixture/seed data is used.

1. Copy `.env.example` to `.env.production` and inject the real values through
   the deployment secret manager.
2. Apply and validate migrations from the release workspace with
   `DATABASE_URL` set: `pnpm db:validate` followed by the approved migration
   command.
3. Start the API with `docker compose --env-file infra/production/.env.production
   -f infra/production/docker-compose.yml up -d --build`.
4. Verify authenticated `GET /v1/health` is `200` before running the A1-A9
   rehearsal matrix.

Supabase remains responsible for managed backups and point-in-time recovery.
The API is stateless; recovery consists of restoring Supabase, re-injecting
the secret set, and rebuilding the pinned image. The healthcheck is the
minimum liveness signal for the deployment monitor.

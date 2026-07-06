# docker/

Local infrastructure for development.

- `docker-compose.yml` (repo root) starts PostgreSQL and Redis.
- `postgres/init.sql` runs on first DB creation and provisions the `police` schema.
- Application service definitions (api, web) are present but commented out in
  compose until you want containerized app runs; day-to-day dev runs the apps
  directly (see root README).

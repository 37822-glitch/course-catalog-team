# Deploying Forma on a Docker host

## Live deployment

The [public catalog](https://asyncmesh.net/courses) and [API health check](https://api.asyncmesh.net/health) use Let's Encrypt certificates. The existing Caddy instance on the VPS forwards requests to the isolated Forma web and API containers. It also handles `wss://api.asyncmesh.net/ws` and redirects `www` to the primary domain. PostgreSQL and lesson videos use separate persistent volumes. On this shared host, keep the existing gateway in place and use the host-specific Compose override.

## New host with a dedicated gateway

Use a separate Docker Compose project and fresh volumes for production. The provided overlay exposes only ports 80 and 443 through Caddy. Caddy routes two hostnames to the web and API services and proxies the WebSocket upgrade on the API host. It stores TLS state in a named volume. Caddy is used for automatic certificates and streamed reverse proxying, so Node and Python can remain private on the Compose network.

1. Provide two public DNS records pointing to a host with persistent storage and open inbound TCP 80 and 443. Install Docker and Compose supporting the `!override` tag (v2.24.4 or later).
2. Check out the reviewed code on the host. Copy `.env.example` to `.env` and restrict the file to its owner. Set `ENV=production`, `GRAPHQL_INTROSPECTION=false`, and set `FRONTEND_ORIGIN` and `WEB_URL` to the full HTTPS web origin without a trailing slash. Set `NEXT_PUBLIC_API_URL` to the HTTPS API origin and `NEXT_PUBLIC_WS_URL` to its `wss://` address ending in `/ws`. Keep the internal `API_URL=http://api:8000`.
3. Supply two different long random secrets through the host's private environment. Run `openssl rand -hex 48` separately for each. Use one as `SECRET_KEY`. Use the other as `POSTGRES_PASSWORD` and replace the password marker in `DATABASE_URL` with that same value. Set `ADMIN_EMAIL` and a unique `ADMIN_PASSWORD` of 15–128 characters. Never commit that file. The initial admin is created once. Subsequent environment edits do not reset passwords.
4. Run the following commands in a dedicated shell in the project directory.

```sh
export COMPOSE_PROJECT_NAME=forma-production
export COMPOSE_FILE=docker-compose.yml:docker-compose.production.yml
docker compose config --quiet
docker compose up --build -d --wait
docker compose ps
docker compose exec api alembic check
```

5. Check HTTPS on both hosts, HSTS on the frontend and `/health` on the API. Verify that API `/docs`, `/redoc` and `/openapi.json` give 404, GraphQL introspection fails and demo credentials give 401. Check that no backend, database or internal web port is public. Keep the two environment exports in the shell for later Compose commands.
6. Sign in as the production administrator. Create a course and upload a lesson. Verify registration, browser seeking, progress and live counters from a separate account. Restart with `docker compose down` followed by `docker compose up -d --wait` and verify the same video and progress. Take coordinated backups of the database and videos before upgrades.
7. Caddy has no configured request body cap in this setup. Check the actual path through any additional platform proxy with a file near `MAX_VIDEO_MB`, a slow transfer, a Range request and a long-lived WebSocket. Increase external limits and timeouts if necessary. Rebuild web on any public endpoint change.
8. If enabling live AI, set the secret only on the API and follow the reindex instructions in the README. Confirm the provider budget before sending requests. Publish the verified web URL in the README and submit it with the repository link.

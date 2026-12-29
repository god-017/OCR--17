# Security Baseline Guide — OpenNotebook AI

## 1. Security Controls Implemented

| Layer | Control | Implementation Reference |
|---|---|---|
| Transport Security | HTTPS TLS 1.2/1.3 & HTTP->HTTPS 301 Redirect | `deploy/nginx/nginx.conf` |
| Response Hardening | HSTS, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, CSP | `deploy/nginx/nginx.conf`, `backend/app/main.py` |
| Authentication | Mandatory Bearer Token Authentication (`OPENNOTEBOOK_AUTH_ENABLED=True`) with PBKDF2-HMAC-SHA256 (`200,000` iterations + random 16-byte salt) + HMAC-SHA256 signed session tokens | `backend/app/services/auth.py`, `backend/app/routes/auth.py` |
| Role-Based Access Control (RBAC) | Three roles: `admin` (full access + user management + OCR/model settings), `analyst` (upload/delete/compare/chat), `viewer` (read-only access + chat) | `backend/app/services/auth.py` (`require_role`), applied across routes |
| Brute-Force & Rate Limiting | Nginx `login_limit` (`5 req/min`) + `api_limit` (`30 req/s`) + FastAPI sliding-window per-IP limiter (`RATE_LIMIT_PER_MINUTE`) | `deploy/nginx/nginx.conf`, `backend/app/main.py` |
| Cloud Data Leakage Block | `ALLOW_CLOUD_OCR=False` default blocks Baidu credentials & cloud engine switching (`403 Forbidden`); PO Comparison strictly enforces on-device OCR | `backend/app/config.py`, `routes/ocr.py`, `routes/documents.py` |
| Upload & Path Traversal Safety | Upload filenames stripped to basename (`Path(...).name`), extension allowlist, `MAX_UPLOAD_SIZE_MB=100` / Nginx `110M`, canonical `.resolve().is_relative_to(...)` bounds before reads/deletes | `backend/app/routes/documents.py`, `po_comparison.py` |
| Sensitive File Blocking | Nginx explicitly denies `.env`, `.db`, `.sqlite*`, `.log`, `.bak`, `/data`, `/logs`, `/config` | `deploy/nginx/nginx.conf` |
| Security Audit Trail | Rotating `logs/audit.log` tracks logins, failures, user CRUD, uploads, deletes, PO comparisons, and rate-limit blocks without logging confidential document contents | `backend/app/services/logging_config.py` |
| Network Isolation | Backend (`8765`) and Ollama (`11434`) have zero published host ports; accessible solely over `opennotebook-internal` Docker bridge | `docker-compose.yml` |

## 2. Production Hardening Checklist for Company Admins

1. Generate a unique 64-character `OPENNOTEBOOK_SECRET_KEY` in `.env` — changing this key immediately invalidates all active tokens.
2. Rotate `OPENNOTEBOOK_ADMIN_PASSWORD` immediately after initial login and provision per-employee accounts with least-privilege roles (`analyst` or `viewer`) via `POST /api/auth/users`.
3. Keep `DEBUG=False` in `.env` so Swagger UI (`/api/docs`) and verbose tracebacks remain disabled.
4. Restrict firewall ingress to TCP `443` (and `80` for HTTPS redirect) on approved corporate VLANs / VPN ranges.

## 3. Enterprise SSO / LDAP / Active Directory Integration Path

The auth dependency in `backend/app/services/auth.py` (`get_current_user` returning `AuthenticatedUser`) is isolated cleanly behind FastAPI dependency injection. To connect company SSO (OIDC / Azure AD / Keycloak / SAML reverse-proxy headers):
1. Configure Nginx or OAuth2 Proxy upstream to validate corporate SSO tokens and inject verified identity headers (`X-Forwarded-User`, `X-Forwarded-Groups`) exclusively over trusted internal proxy hops.
2. Map group claims to `admin` / `analyst` / `viewer` inside `get_current_user` (never trusting client-supplied identity headers unless restricted to internal proxy IPs).

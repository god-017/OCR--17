# SSL/TLS Certificates Directory

Place your company-approved TLS certificate and private key in this folder before starting production services:

- `server.crt` (PEM-encoded public certificate / full chain)
- `server.key` (PEM-encoded private key — NEVER commit to Git!)

For internal pilot testing or bootstrap, `deploy/scripts/install.ps1` can generate an internal self-signed TLS certificate (`server.crt` / `server.key`) using OpenSSL when missing.

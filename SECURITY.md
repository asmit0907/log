# Security policy

## Supported versions

| Version | Supported |
|---|---|
| 1.1.x | Yes |

## Reporting a vulnerability

Use GitHub's private vulnerability reporting (Security tab, "Report a vulnerability"). Do not open a public issue. Include steps to reproduce and impact. This is a volunteer project: expect an acknowledgement within about 7 days, with no guaranteed fix date. Test only against your own instance.

## Built-in controls

scrypt hashes; hashed session and device tokens; HttpOnly SameSite=Strict cookies; CSRF token and Origin check; Host allow-list; login throttling; input validation that never echoes input; parameterised SQL; CSP and security headers; CSV formula neutralising; JSON logs without secrets; non-root, read-only, capability-dropped container; loopback-only defaults.

## Before any real deployment

Add HTTPS and set `LG_COOKIE_SECURE=true`, set `LG_DEMO_ENABLED=false`, add MFA, configure trusted-proxy handling, set log retention, restrict the database file, and get an independent review.

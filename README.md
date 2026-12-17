<img width="942" height="891" alt="Screenshot 2026-12-17 211148" src="https://github.com/user-attachments/assets/035e5fe4-ecc9-438a-8a74-69c32e53b3f3" />
# LoginGuardian

**Intelligent login attack detection that explains every flag.**

![Python](https://img.shields.io/badge/python-3.11%2B-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688) ![License](https://img.shields.io/badge/license-MIT-green) ![Status](https://img.shields.io/badge/status-v1.0%20MVP-orange)

## Problem

A normal login system answers only "is this password right?". It does not tell anyone that five failures came just before a success, or that the success came from an unknown device at an odd hour. LoginGuardian records its **own** sign-in activity, gives each attempt a rule-based risk score from 0 to 100, and shows exactly which signals produced it.

A flag is a reason to look closer. **It is not proof of an attack.**

## Features

- Detects repeated failures, success after failures, password spraying, new device, new IP and unusual hour
- Low / Medium / High levels with a per-signal explanation and next steps
- Users view and export their own history; admins review all activity
- Clearly labelled fictional demo scenarios, kept separate from real history
- Throttling, scrypt password hashing, CSRF protection, strict CSP, CSV-injection protection

## Web interface

- **Overview:** review queue, totals, 14-day trend, signals that fired
- **Activity:** search, filters, paging, CSV export
- **Investigation drawer:** score meter, reasons, advice, earlier attempts, admin verdict
- **Demo lab:** run or reset fictional scenarios
- **How scoring works:** generated from the engine's own rule values

Design rationale: [docs/UI_UX.md](docs/UI_UX.md).

## Architecture

```mermaid
flowchart LR
  B[Browser dashboard] -->|JSON over HTTP| A[FastAPI: validation, auth, CSRF]
  S[Demo simulator] --> A
  F[(Fictional scenario files)] --> A
  A --> T{Throttle check}
  T --> E[Risk engine: pure rules]
  H[(Trusted history)] --> E
  E --> D[(SQLite events)]
  D --> H
  D --> A
  E --> L[JSON logs]
```

```mermaid
sequenceDiagram
  participant X as Attacker (simulated)
  participant A as API
  participant D as SQLite
  participant R as Risk engine
  participant M as Admin dashboard
  loop 5 wrong passwords
    X->>A: POST /api/login
    A->>R: attempt + history
    A->>D: store failure and score
    A-->>X: 401 (no score revealed)
  end
  X->>A: POST /api/login (correct password)
  A->>D: read failures since last success
  A->>R: assess
  R-->>A: High 75 (REPEATED_FAILURES, SUCCESS_AFTER_FAILURES)
  A->>D: store event
  A-->>X: 200
  M->>A: GET /api/events (polls every 5 s)
  A-->>M: flagged event with reasons
```

## Risk rules

| Signal | Points | Condition |
|---|---|---|
| REPEATED_FAILURES | 25 / 40 | 3-4 / 5+ failures for one account in 15 minutes |
| SUCCESS_AFTER_FAILURES | 35 | Success after 3+ failures |
| PASSWORD_SPRAY | 40 | One IP fails against 4+ accounts |
| NEW_DEVICE | 20 | Unknown device (needs 3 earlier successes) |
| NEW_IP | 15 | Unknown IP (needs 3 earlier successes) |
| UNUSUAL_HOUR | 15 | More than 3 hours from any usual hour (needs 5 successes) |

Total is capped at 100. **Low** 0-29, **Medium** 30-59, **High** 60-100. These weights are hand-chosen defaults, not values fitted to real data.

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.11+ | Readable rules, fast setup |
| API | FastAPI + Uvicorn | Typed validation, small footprint |
| Storage | SQLite (standard library) | No database server to install or crash during a demo |
| Hashing | scrypt (standard library) | Memory-hard, no extra dependency |
| UI | HTML, CSS, JavaScript modules (no framework) | No build step, no CDN, works offline under a strict CSP |
| QA | pytest, Ruff, Bandit, pip-audit | Tests, lint, static and dependency checks |

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/setup.py            # creates .env and prints random passwords
python scripts/run.py              # http://127.0.0.1:8000
```

Docker: `python scripts/setup.py && docker compose up --build`

## Usage

```bash
python scripts/demo_simulator.py               # all fictional scenarios
python scripts/demo_simulator.py brute_force   # one scenario
python scripts/demo_simulator.py --live        # real wrong-password attempts on your local demo user
python scripts/demo_simulator.py --offline     # no server needed
python scripts/create_user.py bob              # add an account
python scripts/reset_password.py bob           # new password, ends sessions
```

Dashboard: sign in as `admin` (everything) or `alice` (own history). API reference: [docs/API.md](docs/API.md).

## Screenshots

| Dashboard | Alert explanation |
|---|---|
| ![Overview]("<img width="1307" height="898" alt="Screenshot 2026-12-17 205849" src="https://github.com/user-attachments/assets/19e2eee8-447c-40ba-b53f-6edc0f8436b1" />
") | ![Drawer]("<img width="942" height="891" alt="Screenshot 2026-12-17 211148" src="https://github.com/user-attachments/assets/cfc3a514-4044-4edf-b07a-5f307ff15356" />
") |
| ![Activity]("<img width="1317" height="872" alt="Screenshot 2026-12-17 210312" src="https://github.com/user-attachments/assets/12b4e149-e636-4bb1-be77-3ddd97147adc" />
") | ![Demo lab]("<img width="968" height="903" alt="Screenshot 2026-12-17 210421" src="https://github.com/user-attachments/assets/26f8bb88-6682-447c-b9af-e6da3cef4cef" />
") |

## Testing

```bash
pip install -r requirements-dev.txt
pytest -q          # expected: 97 passed
ruff check .
bandit -q -r src scripts
pip-audit -r requirements.txt
```

## Documentation

[Setup](docs/SETUP.md) · [Architecture](docs/ARCHITECTURE.md) · [UI/UX](docs/UI_UX.md) · [API](docs/API.md) · [Threat model](docs/THREAT_MODEL.md) · [Demo kit](docs/DEMO_GUIDE.md) · [Publishing](docs/PUBLISHING.md) · [Security](SECURITY.md)

## Roadmap

- **v1.2:** TOTP multi-factor step-up for High risk, long-window slow-guessing rule, log retention, configurable weights
- **v2.0:** PostgreSQL, webhook/SIEM export, user notifications, trusted-proxy support, breached-password check

## Ethical use and legal disclaimer

For education, defence and authorised lab use only. Run the simulator only against your own local instance. Login records contain personal data (usernames, IP addresses): tell users they are recorded, limit access and retention, and follow the privacy law that applies to you. Provided as is, without warranty. It is not a certified or production-audited security product.

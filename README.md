# Automated Network Change Rollback Tool (IT26210 — Group 4)

**Topic #8:** Automated network configuration management and rollback system for Cisco IOS XE devices using **NETCONF/YANG**, **Python (`ncclient`)**, **Webex Teams API**, and **CI/CD (Jenkins + GitHub Actions)**.

## Overview

When network configuration changes are pushed sequentially, a mid-flight failure can leave a device in an inconsistent state. This tool automates the safe change lifecycle:

1. Connects to a Cisco IOS XE device over **NETCONF (TCP Port 830)** with retry handling.
2. Captures a timestamped XML `<running-config>` backup in `backups/`.
3. Applies 3 sequential YANG/XML configuration changes (with a toggleable fault on Change 3 for testing and live demo).
4. Automatically catches `RPCError` / exceptions, triggers a **rollback** that removes the interfaces the changes created (`Loopback101`, `Loopback102`), and sends a real-time alert to **Webex Teams**.

---

## Team Roles

| Member     | Role                                | Core Responsibilities                                                                  |
| :--------- | :---------------------------------- | :------------------------------------------------------------------------------------- |
| **Karl**   | Scrum Leader & NETCONF/YANG Lead    | Repo setup, `src/netconf_manager.py`, XML backup/rollback logic, Agile tracking        |
| **Jarvey** | Lead App & QA/CI-CD Engineer        | `src/main.py` orchestrator, `tests/test_rollback.py`, `Jenkinsfile` & Jenkins pipeline |
| **Remiel** | Webex API Specialist & Video Lead   | `src/webex_notifier.py`, Webex Bot/Room alerting, demo video production                |
| **Glenn**  | Scrum Recorder & Documentation Lead | Technical documentation, Agile/PR evidence, Related Literature & formatting            |

---

## Project Structure

```text
IT26210-Final-Project-GRP4/
├── .github/workflows/
│   └── ci.yml                 # Automated PR unit test checks (GitHub Actions)
├── backups/
│   └── .gitkeep               # Local XML running-config backups are written here (do not commit them)
├── src/
│   ├── __init__.py
│   ├── netconf_manager.py     # NETCONF SSH connection, XML backup, 3 changes, rollback
│   ├── webex_notifier.py      # Webex Teams REST API alerting (Markdown messages)
│   └── main.py                # Workflow engine: backup -> changes -> rollback -> alert
├── tests/
│   ├── __init__.py
│   ├── test_rollback.py       # Mocked unit tests for main.py (rollback & error handling)
│   └── test_webex_notifier.py # Mocked unit tests for the Webex notifier
├── Jenkinsfile                # Declarative Jenkins pipeline: venv, lint, tests, reporting
├── requirements.txt           # Python dependencies
└── README.md
```

---

## Branching Strategy & Git Workflow

We follow a **GitFlow-lite** workflow to keep `main` stable and document our Agile collaboration through Pull Requests.

| Branch                | Purpose                                                                                                                                                                     | Direct Push Allowed?              |
| :-------------------- | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :-------------------------------- |
| `main`                | **Production / Final Submission.** Only contains fully tested, demo-ready code merged from `dev`.                                                                           | **No** (PR from `dev` only)       |
| `dev`                 | **Integration Branch.** All completed feature branches merge here first for integration testing.                                                                            | **No** (PR from `feature/*` only) |
| `feature/<task-name>` | **Active Development.** Individual branches for each module (e.g., `feature/netconf-manager`, `feature/webex-notifier`, `feature/main-orchestrator`, `feature/jenkins-ci`). | **Yes**                           |

### How to Contribute (Step-by-Step)

1. **Always start from the latest `dev` branch:**
   ```bash
   git checkout dev
   git pull origin dev
   ```
2. **Create your feature branch:**
   ```bash
   git checkout -b feature/your-task-name
   ```
3. **Make your changes, test locally, then stage and commit:**
   ```bash
   git add <files>
   git commit -m "feat: short description of what you built"
   ```
4. **Push your branch to GitHub:**
   ```bash
   git push -u origin feature/your-task-name
   ```
5. **Open a Pull Request on GitHub:**
   - Set **base:** `dev` ← **compare:** `feature/your-task-name`.
   - Wait for the **GitHub Actions (`PR Automated Checks`)** checkmark to turn green.
   - Assign at least one teammate as a **Reviewer** before merging.

> **Security Rule:** Never commit real Cisco sandbox passwords, `.env` files, Webex Bot tokens, or `backups/*.xml` files.

---

## Local Development Setup

### Prerequisites

- Python 3.12 recommended (used by GitHub Actions and Jenkins; also tested locally on 3.15)
- Git
- Access to a Cisco IOS XE device with NETCONF enabled on port `830` (Cisco DevNet **Catalyst 9000v Always-On Sandbox** or local **CSR1000v VM**)

### 1. Clone the Repository

```bash
git clone https://github.com/redJoshh/IT26210-Final-Project-GRP4.git
cd IT26210-Final-Project-GRP4
git checkout dev
```

### 2. Create and Activate a Virtual Environment

**Windows (PowerShell):**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**macOS / Linux: TESTING**

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

_(Verify installation with `python -c "import ncclient, requests, lxml; print('Ready!')"`. )_

### 4. Configure Environment Variables (Required)

`src/main.py` reads all connection details and secrets from these six environment variables and exits with a clear message if any is missing. Never hardcode credentials in Python files. Set them in your terminal session before a live run:

**Windows (PowerShell):**

```powershell
$env:NETCONF_HOST="devnetsandboxiosxec9k.cisco.com"
$env:NETCONF_PORT="830"
$env:NETCONF_USER="your_sandbox_username"
$env:NETCONF_PASS="your_sandbox_password"
$env:WEBEX_TOKEN="your_webex_bot_token"
$env:WEBEX_ROOM_ID="your_webex_room_id"
```

**macOS / Linux:**

```bash
export NETCONF_HOST="devnetsandboxiosxec9k.cisco.com"
export NETCONF_PORT="830"
export NETCONF_USER="your_sandbox_username"
export NETCONF_PASS="your_sandbox_password"
export WEBEX_TOKEN="your_webex_bot_token"
export WEBEX_ROOM_ID="your_webex_room_id"
```

---

## Running the Tool

```bash
python src/main.py              # Demo: Change 3 has an invalid netmask, so rollback runs
python src/main.py --no-fault   # All 3 changes are applied (no rollback)
```

**What happens:** connect over NETCONF → save the `<running-config>` backup to `backups/` → apply Changes 1–3 in order. If a change fails, the remaining changes are skipped, `rollback()` runs, and a Webex alert is sent with the device, the failed change, the raw RPC error and the rollback status. The NETCONF session is always closed at the end.

| Exit code | Meaning                                                                              |
| :-------- | :----------------------------------------------------------------------------------- |
| `0`       | All 3 changes applied                                                                |
| `1`       | A change failed and the rollback completed without error                             |
| `2`       | A change failed and the rollback also failed                                         |
| `3`       | Failed before any change (missing env vars, connection or backup) — no alert is sent |

A failed Webex alert is logged but never changes the exit code.

---

## Running Tests & CI/CD

### Run Unit Tests Locally

```bash
python -m unittest discover -s tests -v
```

The 22 tests use `unittest.mock` in place of the router and Webex, so they need no device, no credentials and no network.

### Lint (same check as Jenkins)

```bash
pip install flake8
flake8 --max-line-length=100 src tests
```

### Verify Port 830 Reachability (Cisco Sandbox)

```powershell
Test-NetConnection -ComputerName devnetsandboxiosxec9k.cisco.com -Port 830
```

_(If `TcpTestSucceeded` is `False`, wait 1–2 minutes for the shared Always-On sandbox to finish spinning up, or switch to a local CSR1000v VM.)_

### CI/CD Pipelines

- **GitHub Actions (`.github/workflows/ci.yml`):** Automatically installs dependencies and runs `unittest` on every Pull Request targeting `dev` or `main`.
- **Jenkins (`Jenkinsfile`):** Declarative pipeline triggered by a GitHub push webhook (`githubPush()`). Stages: **Checkout → Setup venv → Lint (flake8) → Unit Tests → Status Reporting**. Lint and test output is saved to `reports/` and archived with every build. Runs on Linux (`sh`) or Windows (`bat`) agents.

### Jenkins Setup (summary)

1. Install Jenkins LTS with **Java 21** and the suggested plugins (includes Git, Pipeline and GitHub).
2. Make Python 3.12 available to Jenkins. On Windows, add a global environment variable `PATH+PYTHON` = `C:\Program Files\Python312` (Manage Jenkins → System).
3. Create a **Pipeline** job: _Pipeline script from SCM_ → Git → this repository's URL → Script Path `Jenkinsfile`, and tick **GitHub hook trigger for GITScm polling**.
4. Expose Jenkins to GitHub (e.g. `cloudflared tunnel --url http://localhost:8080`), set the Jenkins URL to the public address, and add a repository webhook to `https://<public-address>/github-webhook/` (content type `application/json`, push events).

## Architectural Diagram for Automated Network Change Rollback Tool for 4ITE

[![Architecture diagram of redjoshh/it26210-final-project-grp4](https://gitdiagram.com/redjoshh/it26210-final-project-grp4/diagram.png)](https://gitdiagram.com/redjoshh/it26210-final-project-grp4?utm_source=readme&utm_medium=picture)

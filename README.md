# Automated Network Change Rollback Tool (IT26210 — Group 4)

**Topic #8:** Automated network configuration management and rollback system for Cisco IOS XE devices using **NETCONF/YANG**, **Python (`ncclient`)**, **Webex Teams API**, and **CI/CD (Jenkins + GitHub Actions)**.

## Overview

When network configuration changes are pushed sequentially, a mid-flight failure can leave a device in an inconsistent state. This tool automates the safe change lifecycle:
1. Connects to a Cisco IOS XE device over **NETCONF (TCP Port 830)** with retry handling.
2. Captures a timestamped XML `<running-config>` backup in `backups/`.
3. Applies 3 sequential YANG/XML configuration changes (with a toggleable fault on Change 3 for testing and live demo).
4. Automatically catches `RPCError` / exceptions, triggers a **rollback** to restore the pre-change state, and sends a real-time alert to **Webex Teams**.

---

## Team Roles

| Member | Role | Core Responsibilities |
| :--- | :--- | :--- |
| **Karl** | Scrum Leader & NETCONF/YANG Lead | Repo setup, `src/netconf_manager.py`, XML backup/rollback logic, Agile tracking |
| **Jarvey** | Lead App & QA/CI-CD Engineer | `src/main.py` orchestrator, `tests/test_rollback.py`, `Jenkinsfile` & Jenkins pipeline |
| **Remiel** | Webex API Specialist & Video Lead | `src/webex_notifier.py`, Webex Bot/Room alerting, demo video production |
| **Glenn** | Scrum Recorder & Documentation Lead | Technical documentation, Agile/PR evidence, Related Literature & formatting |

---

## Project Structure

```text
IT26210-Final-Project-GRP4/
├── .github/workflows/
│   └── ci.yml                 # Automated PR unit test checks (GitHub Actions)
├── backups/
│   └── .gitkeep               # Stores local XML running-config backups (ignored by Git)
├── src/
│   ├── __init__.py
│   ├── netconf_manager.py     # NETCONF SSH connection, XML backup, 3 changes, rollback
│   ├── webex_notifier.py      # Webex Teams REST API alerting (in progress)
│   └── main.py                # Main CLI/pipeline orchestrator (in progress)
├── tests/
│   ├── __init__.py
│   └── test_rollback.py       # Unit tests for rollback & error handling
├── Jenkinsfile                # Declarative Jenkins CI/CD pipeline
├── requirements.txt           # Python dependencies
└── README.md
```

---

## Branching Strategy & Git Workflow

We follow a **GitFlow-lite** workflow to keep `main` stable and document our Agile collaboration through Pull Requests.

| Branch | Purpose | Direct Push Allowed? |
| :--- | :--- | :--- |
| `main` | **Production / Final Submission.** Only contains fully tested, demo-ready code merged from `dev`. | **No** (PR from `dev` only) |
| `dev` | **Integration Branch.** All completed feature branches merge here first for integration testing. | **No** (PR from `feature/*` only) |
| `feature/<task-name>` | **Active Development.** Individual branches for each module (e.g., `feature/netconf-manager`, `feature/webex-notifier`, `feature/main-orchestrator`, `feature/jenkins-ci`). | **Yes** |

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
   * Set **base:** `dev` ← **compare:** `feature/your-task-name`.
   * Wait for the **GitHub Actions (`PR Automated Checks`)** checkmark to turn green.
   * Assign at least one teammate as a **Reviewer** before merging.

> **Security Rule:** Never commit real Cisco sandbox passwords, `.env` files, Webex Bot tokens, or `backups/*.xml` files.

---

## Local Development Setup

### Prerequisites
* Python 3.10+ (tested on Python 3.12 and 3.14)
* Git
* Access to a Cisco IOS XE device with NETCONF enabled on port `830` (Cisco DevNet **Catalyst 9000v Always-On Sandbox** or local **CSR1000v VM**)

### 1. Clone the Repository
```bash
git clone [https://github.com/redJoshh/IT26210-Final-Project-GRP4.git](https://github.com/redJoshh/IT26210-Final-Project-GRP4.git)
cd IT26210-Final-Project-GRP4
git checkout dev
```

### 2. Create and Activate a Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

*(Verify installation with `python -c "import ncclient, requests, lxml; print('Ready!')"`. )*

### 4. Configure Environment Variables (Recommended)
Do not hardcode credentials in Python files. Set them in your terminal session before running live tests:

**Windows (PowerShell):**
```powershell
$env:ROUTER_HOST="devnetsandboxiosxec9k.cisco.com"
$env:ROUTER_USER="your_sandbox_username"
$env:ROUTER_PASS="your_sandbox_password"
$env:WEBEX_TOKEN="your_webex_bot_token"
$env:WEBEX_ROOM_ID="your_webex_room_id"
```

---

## Running Tests & CI/CD

### Run Unit Tests Locally
```bash
python -m unittest discover -s tests
```

### Verify Port 830 Reachability (Cisco Sandbox)
```powershell
Test-NetConnection -ComputerName devnetsandboxiosxec9k.cisco.com -Port 830
```
*(If `TcpTestSucceeded` is `False`, wait 1–2 minutes for the shared Always-On sandbox to finish spinning up, or switch to a local CSR1000v VM.)*

### CI/CD Pipelines
* **GitHub Actions (`.github/workflows/ci.yml`):** Automatically installs dependencies and runs `unittest` on every Pull Request targeting `dev` or `main`.
* **Jenkins (`Jenkinsfile`):** Declarative pipeline configured for Jenkins SCM execution covering environment setup, automated testing, and validation stages.

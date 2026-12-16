"""Automated Network Change Rollback Tool: workflow engine.

Flow: connect -> back up running-config -> apply 3 changes in order.
If a change fails: roll back -> send a Webex alert. Always disconnect.

Exit codes:
    0  all changes applied
    1  a change failed and the rollback completed without error
    2  a change failed and the rollback also failed
    3  failed before any change (env vars, connect or backup)

Usage:
    Set NETCONF_HOST, NETCONF_PORT, NETCONF_USER, NETCONF_PASS,
    WEBEX_TOKEN and WEBEX_ROOM_ID in the environment, then run:

    python src/main.py              # demo: Change 3 fails, rollback runs
    python src/main.py --no-fault   # all 3 changes are applied
"""

import argparse
import datetime
import logging
import os
import sys

EXIT_OK = 0
EXIT_ROLLED_BACK = 1
EXIT_ROLLBACK_FAILED = 2
EXIT_PRECHANGE_FAILED = 3

REQUIRED_ENV_VARS = (
    "NETCONF_HOST",
    "NETCONF_PORT",
    "NETCONF_USER",
    "NETCONF_PASS",
    "WEBEX_TOKEN",
    "WEBEX_ROOM_ID",
)

ROLLBACK_OK_TEXT = "Rollback completed without error"

logger = logging.getLogger("rollback_tool")


def describe_error(err):
    """Return 'ErrorType: message' so the raw RPC error text is kept."""
    return f"{type(err).__name__}: {err}"


def build_alert(device, failed_change, error_text, rollback_status):
    """Build the Markdown incident message sent to Webex."""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return (
        "### Network change failed: automated rollback triggered\n"
        f"- **Device:** {device}\n"
        f"- **Failed change:** {failed_change}\n"
        f"- **Error:** `{error_text}`\n"
        f"- **Rollback status:** {rollback_status}\n"
        f"- **Time:** {timestamp}"
    )


def send_alert_safely(notifier, message):
    """Send the alert; a failed alert is logged but never raised."""
    try:
        sent = notifier.send_alert(message)
    except Exception as err:
        logger.error("Webex alert raised an error: %s", type(err).__name__)
        return False
    if sent:
        logger.info("Webex alert sent")
    else:
        logger.error("Webex alert was NOT sent")
    return bool(sent)


def handle_failure(nm, notifier, failed_change, err):
    """Roll back after a failed change, alert Webex, return the exit code."""
    logger.warning("Starting automated rollback...")
    try:
        nm.rollback()
        rollback_status = ROLLBACK_OK_TEXT
        exit_code = EXIT_ROLLED_BACK
        logger.info(rollback_status)
    except Exception as rb_err:
        rollback_status = f"Rollback FAILED: {describe_error(rb_err)}"
        exit_code = EXIT_ROLLBACK_FAILED
        logger.error(rollback_status)

    message = build_alert(
        nm.host, failed_change, describe_error(err), rollback_status
    )
    send_alert_safely(notifier, message)
    return exit_code


def run_transaction(nm, notifier, simulate_failure):
    """Back up, apply each change in order, roll back on the first error."""
    step = "connect"
    try:
        nm.connect()
        logger.info("Connected to %s:%s over NETCONF", nm.host, nm.port)
        step = "backup"
        backup_file = nm.backup_running_config()
        logger.info("Running-config backup saved: %s", backup_file)
        step = "load changes"
        changes = nm.get_proposed_changes(simulate_failure=simulate_failure)
    except Exception as err:
        logger.error("%s failed before any change: %s",
                     step, describe_error(err))
        return EXIT_PRECHANGE_FAILED

    for name, payload in changes:
        logger.info("Applying %s ...", name)
        try:
            nm.apply_change(payload)
        except Exception as err:
            logger.error("%s FAILED: %s", name, describe_error(err))
            return handle_failure(nm, notifier, name, err)
        logger.info("%s applied", name)

    logger.info("All %d changes applied successfully", len(changes))
    return EXIT_OK


def run(nm, notifier, simulate_failure=True):
    """Run the full workflow. nm and notifier can be mocks in tests."""
    try:
        return run_transaction(nm, notifier, simulate_failure)
    finally:
        try:
            nm.disconnect()
            logger.info("NETCONF session closed")
        except Exception as err:
            logger.warning("Disconnect failed: %s", type(err).__name__)


def load_config(environ):
    """Read settings from env vars. Returns (config, list_of_missing)."""
    missing = [name for name in REQUIRED_ENV_VARS if not environ.get(name)]
    config = {name: environ.get(name) for name in REQUIRED_ENV_VARS}
    return config, missing


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Back up, apply 3 NETCONF changes, roll back on error."
    )
    parser.add_argument(
        "--no-fault",
        action="store_true",
        help="use a valid mask on Change 3 (no deliberate failure)",
    )
    return parser.parse_args(argv)


def main(argv=None, environ=None):
    args = parse_args(argv)
    environ = os.environ if environ is None else environ

    config, missing = load_config(environ)
    if missing:
        logger.error("Missing required environment variables: %s",
                     ", ".join(missing))
        return EXIT_PRECHANGE_FAILED

    try:
        port = int(config["NETCONF_PORT"])
    except ValueError:
        logger.error("NETCONF_PORT must be a number")
        return EXIT_PRECHANGE_FAILED

    # Imported here so the tests can run without these modules' dependencies.
    try:
        from netconf_manager import NetconfManager
        from webex_notifier import WebexNotifier
    except ImportError as err:
        logger.error("Cannot import project modules: %s", err)
        return EXIT_PRECHANGE_FAILED

    nm = NetconfManager(
        host=config["NETCONF_HOST"],
        port=port,
        username=config["NETCONF_USER"],
        password=config["NETCONF_PASS"],
    )
    notifier = WebexNotifier(config["WEBEX_TOKEN"], config["WEBEX_ROOM_ID"])

    return run(nm, notifier, simulate_failure=not args.no_fault)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
    )
    # Hide ncclient's XML dumps and paramiko's SSH chatter; keep their warnings.
    for lib in ("ncclient", "paramiko"):
        logging.getLogger(lib).setLevel(logging.WARNING)
    sys.exit(main())

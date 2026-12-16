"""Unit tests for main.py: the rollback workflow, with no network access.

The router (NetconfManager) and Webex (WebexNotifier) are replaced with
unittest.mock objects, so these tests need neither ncclient nor a device.
"""

import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import main  # noqa: E402

DEVICE = "10.10.20.48"
FAKE_PASSWORD = "fake-pass-SECRET-1"
FAKE_TOKEN = "fake-token-SECRET-2"
RPC_ERROR_TEXT = "invalid value 255.255.255.999 for netmask"

CHANGES = [
    ("Change 1: Provision Loopback101", "<config>1</config>"),
    ("Change 2: Update Loopback101 Description", "<config>2</config>"),
    ("Change 3: Provision Loopback102", "<config>3</config>"),
]

FULL_ENV = {
    "NETCONF_HOST": DEVICE,
    "NETCONF_PORT": "830",
    "NETCONF_USER": "admin",
    "NETCONF_PASS": FAKE_PASSWORD,
    "WEBEX_TOKEN": FAKE_TOKEN,
    "WEBEX_ROOM_ID": "room-abc",
}


class RPCError(Exception):
    """Stand-in for ncclient.operations.rpc.RPCError (ncclient not needed)."""


def make_nm(apply_side_effect=None):
    """A mock NetconfManager that backs up and applies changes successfully."""
    nm = mock.Mock(host=DEVICE, port=830)
    nm.connect.return_value = True
    nm.backup_running_config.return_value = "backups/test_backup.xml"
    nm.get_proposed_changes.return_value = CHANGES
    nm.apply_change.side_effect = apply_side_effect
    return nm


def make_notifier(sent=True):
    notifier = mock.Mock()
    notifier.send_alert.return_value = sent
    return notifier


class WorkflowTestCase(unittest.TestCase):
    def run_quietly(self, nm, notifier, **kwargs):
        """Call main.run() and capture its logs instead of printing them."""
        with self.assertLogs(level="DEBUG") as logs:
            code = main.run(nm, notifier, **kwargs)
        return code, "\n".join(logs.output)

    def alert_text(self, notifier):
        notifier.send_alert.assert_called_once()
        return notifier.send_alert.call_args[0][0]


class TestHappyPath(WorkflowTestCase):
    def test_all_three_changes_applied(self):
        nm, notifier = make_nm(), make_notifier()

        code, _ = self.run_quietly(nm, notifier)

        self.assertEqual(code, main.EXIT_OK)
        self.assertEqual(nm.apply_change.call_count, 3)
        nm.apply_change.assert_has_calls(
            [mock.call(payload) for _, payload in CHANGES]
        )
        nm.rollback.assert_not_called()
        notifier.send_alert.assert_not_called()
        nm.disconnect.assert_called_once()

    def test_backup_happens_before_first_change(self):
        nm = make_nm()

        self.run_quietly(nm, make_notifier())

        names = [c[0] for c in nm.method_calls]
        self.assertLess(names.index("backup_running_config"),
                        names.index("apply_change"))


class TestChangeFailure(WorkflowTestCase):
    def test_rpc_error_on_change_3_triggers_rollback_and_alert(self):
        nm = make_nm(apply_side_effect=[None, None, RPCError(RPC_ERROR_TEXT)])
        notifier = make_notifier()

        code, _ = self.run_quietly(nm, notifier)

        self.assertEqual(code, main.EXIT_ROLLED_BACK)
        self.assertEqual(nm.apply_change.call_count, 3)
        nm.rollback.assert_called_once()
        nm.disconnect.assert_called_once()

        alert = self.alert_text(notifier)
        self.assertIn(DEVICE, alert)
        self.assertIn("Change 3: Provision Loopback102", alert)
        self.assertIn(f"RPCError: {RPC_ERROR_TEXT}", alert)
        self.assertIn("Rollback completed without error", alert)
        self.assertNotIn("restored", alert.lower())

    def test_failure_on_change_1_stops_remaining_changes(self):
        nm = make_nm(apply_side_effect=RPCError("bad payload"))

        code, _ = self.run_quietly(nm, make_notifier())

        self.assertEqual(code, main.EXIT_ROLLED_BACK)
        nm.apply_change.assert_called_once()
        nm.rollback.assert_called_once()

    def test_rollback_failure_returns_2_and_alert_says_so(self):
        nm = make_nm(apply_side_effect=[None, None, RPCError(RPC_ERROR_TEXT)])
        nm.rollback.side_effect = RuntimeError("session dropped")
        notifier = make_notifier()

        code, _ = self.run_quietly(nm, notifier)

        self.assertEqual(code, main.EXIT_ROLLBACK_FAILED)
        alert = self.alert_text(notifier)
        self.assertIn("Rollback FAILED: RuntimeError: session dropped", alert)
        self.assertNotIn("Rollback completed without error", alert)
        nm.disconnect.assert_called_once()


class TestAlertFailure(WorkflowTestCase):
    def test_alert_returning_false_keeps_exit_code(self):
        nm = make_nm(apply_side_effect=[None, None, RPCError(RPC_ERROR_TEXT)])

        code, logs = self.run_quietly(nm, make_notifier(sent=False))

        self.assertEqual(code, main.EXIT_ROLLED_BACK)
        self.assertIn("Webex alert was NOT sent", logs)

    def test_alert_raising_keeps_exit_code(self):
        nm = make_nm(apply_side_effect=[None, None, RPCError(RPC_ERROR_TEXT)])
        notifier = mock.Mock()
        notifier.send_alert.side_effect = ConnectionError("no route")

        code, _ = self.run_quietly(nm, notifier)

        self.assertEqual(code, main.EXIT_ROLLED_BACK)
        nm.disconnect.assert_called_once()


class TestPreChangeFailure(WorkflowTestCase):
    def assert_nothing_changed(self, nm, notifier):
        nm.apply_change.assert_not_called()
        nm.rollback.assert_not_called()
        notifier.send_alert.assert_not_called()  # pre-change: no alert
        nm.disconnect.assert_called_once()

    def test_connect_failure_returns_3_without_alert(self):
        nm, notifier = make_nm(), make_notifier()
        nm.connect.side_effect = TimeoutError("port 830 unreachable")

        code, logs = self.run_quietly(nm, notifier)

        self.assertEqual(code, main.EXIT_PRECHANGE_FAILED)
        nm.backup_running_config.assert_not_called()
        self.assert_nothing_changed(nm, notifier)
        self.assertIn("connect failed before any change", logs)

    def test_backup_failure_returns_3_without_alert(self):
        nm, notifier = make_nm(), make_notifier()
        nm.backup_running_config.side_effect = RPCError("get-config denied")

        code, logs = self.run_quietly(nm, notifier)

        self.assertEqual(code, main.EXIT_PRECHANGE_FAILED)
        self.assert_nothing_changed(nm, notifier)
        self.assertIn("backup failed before any change", logs)


class TestDisconnect(WorkflowTestCase):
    def test_disconnect_runs_after_unexpected_error(self):
        nm = make_nm()
        nm.get_proposed_changes.return_value = None  # not iterable: TypeError

        with self.assertRaises(TypeError):
            with self.assertLogs(level="DEBUG"):
                main.run(nm, make_notifier())

        nm.disconnect.assert_called_once()

    def test_disconnect_failure_keeps_exit_code(self):
        nm = make_nm()
        nm.disconnect.side_effect = OSError("socket closed")

        code, logs = self.run_quietly(nm, make_notifier())

        self.assertEqual(code, main.EXIT_OK)
        self.assertIn("Disconnect failed", logs)


class TestMainEntryPoint(unittest.TestCase):
    """main(): env vars, --no-fault, and that secrets never reach the logs."""

    def run_main(self, argv, environ, nm=None):
        nm = nm or make_nm()
        fake_netconf = types.ModuleType("netconf_manager")
        fake_netconf.NetconfManager = mock.Mock(return_value=nm)
        fake_webex = types.ModuleType("webex_notifier")
        fake_webex.WebexNotifier = mock.Mock(return_value=make_notifier())
        modules = {"netconf_manager": fake_netconf,
                   "webex_notifier": fake_webex}

        with mock.patch.dict(sys.modules, modules), \
                self.assertLogs(level="DEBUG") as logs:
            code = main.main(argv, environ)
        return code, "\n".join(logs.output), fake_netconf, fake_webex

    def test_missing_env_vars_exit_3_and_leak_no_secrets(self):
        env = dict(FULL_ENV)
        del env["NETCONF_HOST"]
        del env["WEBEX_ROOM_ID"]

        code, logs, fake_netconf, _ = self.run_main([], env)

        self.assertEqual(code, main.EXIT_PRECHANGE_FAILED)
        self.assertIn("NETCONF_HOST", logs)
        self.assertIn("WEBEX_ROOM_ID", logs)
        self.assertNotIn(FAKE_PASSWORD, logs)
        self.assertNotIn(FAKE_TOKEN, logs)
        fake_netconf.NetconfManager.assert_not_called()

    def test_invalid_port_exit_3(self):
        env = dict(FULL_ENV, NETCONF_PORT="eight-thirty")

        code, logs, _, _ = self.run_main([], env)

        self.assertEqual(code, main.EXIT_PRECHANGE_FAILED)
        self.assertIn("NETCONF_PORT must be a number", logs)

    def test_full_failing_run_leaks_no_secrets(self):
        nm = make_nm(apply_side_effect=[None, None, RPCError(RPC_ERROR_TEXT)])

        code, logs, fake_netconf, fake_webex = self.run_main([], FULL_ENV, nm)

        self.assertEqual(code, main.EXIT_ROLLED_BACK)
        self.assertNotIn(FAKE_PASSWORD, logs)
        self.assertNotIn(FAKE_TOKEN, logs)
        fake_netconf.NetconfManager.assert_called_once_with(
            host=DEVICE, port=830, username="admin", password=FAKE_PASSWORD
        )
        fake_webex.WebexNotifier.assert_called_once_with(
            FAKE_TOKEN, "room-abc"
        )

    def test_default_run_simulates_failure(self):
        nm = make_nm()

        self.run_main([], FULL_ENV, nm)

        nm.get_proposed_changes.assert_called_once_with(simulate_failure=True)

    def test_no_fault_flag_disables_simulated_failure(self):
        nm = make_nm()

        code, _, _, _ = self.run_main(["--no-fault"], FULL_ENV, nm)

        self.assertEqual(code, main.EXIT_OK)
        nm.get_proposed_changes.assert_called_once_with(
            simulate_failure=False
        )


if __name__ == "__main__":
    unittest.main()

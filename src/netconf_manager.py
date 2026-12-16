import os
import datetime
import time
import socket
import xml.dom.minidom
from ncclient import manager

# IANA interface type for loopbacks, shared by Change 1 and Change 3.
LOOPBACK_TYPE_XML = (
    '<type xmlns:ianaift="urn:ietf:params:xml:ns:yang:iana-if-type">'
    "ianaift:softwareLoopback</type>"
)


class NetconfManager:
    """Handles NETCONF sessions, XML config backups, 3-step changes, and automated rollback."""

    def __init__(self, host, port=830, username="", password="", backup_dir="backups"):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.backup_dir = backup_dir
        self.connection = None
        self.backup_file = None
        self.baseline_interfaces_xml = None
        os.makedirs(self.backup_dir, exist_ok=True)

    def connect(self, retries=3, delay=5):
        """Establish a NETCONF SSH session over port 830 with retry handling."""
        for attempt in range(1, retries + 1):
            try:
                sock = socket.create_connection((self.host, self.port), timeout=20)
                self.connection = manager.connect(
                    host=self.host,
                    port=self.port,
                    username=self.username,
                    password=self.password,
                    hostkey_verify=False,
                    device_params={"name": "iosxe"},
                    allow_agent=False,
                    look_for_keys=False,
                    timeout=30,
                    sock=sock,
                )
                return self.connection.connected
            except Exception as e:
                if attempt == retries:
                    raise
                print(f"Connection attempt {attempt} failed ({e}). Retrying in {delay}s...")
                time.sleep(delay)

    def disconnect(self):
        """Close the active NETCONF session cleanly."""
        if self.connection and self.connection.connected:
            self.connection.close_session()

    def backup_running_config(self):
        """
        Pulls the full <running-config> via NETCONF <get-config> and saves it as a
        pretty-printed XML file. Also captures the baseline interfaces subtree for clean rollback.
        """
        if not self.connection:
            raise RuntimeError("No active NETCONF connection. Call connect() first.")

        # 1. Full running-config backup
        full_config = self.connection.get_config(source="running")
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.backup_file = os.path.join(
            self.backup_dir, f"{self.host}_running_config_{timestamp}.xml"
        )

        pretty_xml = xml.dom.minidom.parseString(full_config.xml).toprettyxml(indent="  ")
        with open(self.backup_file, "w", encoding="utf-8") as f:
            f.write(pretty_xml)

        # 2. Capture targeted IETF interfaces baseline for safe, fast rollback
        iface_filter = (
            "subtree",
            '<interfaces xmlns="urn:ietf:params:xml:ns:yang:ietf-interfaces"/>',
        )
        baseline_reply = self.connection.get_config(source="running", filter=iface_filter)
        self.baseline_interfaces_xml = baseline_reply.data_xml

        return self.backup_file

    def get_proposed_changes(self, simulate_failure=True):
        """
        Returns the 3 proposed NETCONF XML configuration payloads.
        Set simulate_failure=True to inject an invalid IPv4 mask on Change 3 for the live demo.
        """
        change_1_loopback = f"""
        <config>
            <interfaces xmlns="urn:ietf:params:xml:ns:yang:ietf-interfaces">
                <interface>
                    <name>Loopback101</name>
                    <description>DEVASC Change 1 - Initial Provisioning</description>
                    {LOOPBACK_TYPE_XML}
                    <enabled>true</enabled>
                    <ipv4 xmlns="urn:ietf:params:xml:ns:yang:ietf-ip">
                        <address>
                            <ip>10.101.101.1</ip>
                            <netmask>255.255.255.0</netmask>
                        </address>
                    </ipv4>
                </interface>
            </interfaces>
        </config>
        """

        change_2_description = """
        <config>
            <interfaces xmlns="urn:ietf:params:xml:ns:yang:ietf-interfaces">
                <interface>
                    <name>Loopback101</name>
                    <description>DEVASC Change 2 - Updated Interface Metadata</description>
                </interface>
            </interfaces>
        </config>
        """

        # Change 3: Deliberate fault (invalid netmask 255.255.255.999) triggers NETCONF RPCError
        bad_netmask = "255.255.255.999" if simulate_failure else "255.255.255.0"
        change_3_second_loopback = f"""
        <config>
            <interfaces xmlns="urn:ietf:params:xml:ns:yang:ietf-interfaces">
                <interface>
                    <name>Loopback102</name>
                    <description>DEVASC Change 3 - Secondary Loopback</description>
                    {LOOPBACK_TYPE_XML}
                    <enabled>true</enabled>
                    <ipv4 xmlns="urn:ietf:params:xml:ns:yang:ietf-ip">
                        <address>
                            <ip>10.102.102.1</ip>
                            <netmask>{bad_netmask}</netmask>
                        </address>
                    </ipv4>
                </interface>
            </interfaces>
        </config>
        """

        return [
            ("Change 1: Provision Loopback101", change_1_loopback),
            ("Change 2: Update Loopback101 Description", change_2_description),
            ("Change 3: Provision Loopback102", change_3_second_loopback),
        ]

    def apply_change(self, payload_xml):
        """Pushes a single XML configuration payload to the running datastore."""
        if not self.connection:
            raise RuntimeError("No active NETCONF connection.")
        return self.connection.edit_config(target="running", config=payload_xml)

    def rollback(self):
        """
        Restores the device to its pre-change state by removing the newly provisioned
        test interfaces (Loopback101/Loopback102) so the running-config matches the backup.
        """
        if not self.connection:
            raise RuntimeError("No active NETCONF connection.")

        rollback_payload = """
        <config>
            <interfaces xmlns="urn:ietf:params:xml:ns:yang:ietf-interfaces">
                <interface operation="remove">
                    <name>Loopback101</name>
                </interface>
                <interface operation="remove">
                    <name>Loopback102</name>
                </interface>
            </interfaces>
        </config>
        """
        self.connection.edit_config(target="running", config=rollback_payload)
        return True

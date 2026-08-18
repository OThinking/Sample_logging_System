"""SSH candump stream and line parser."""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from datetime import datetime
from queue import Queue
from typing import Any


LINE_RE = re.compile(
    r"^\((?P<stamp>\d+(?:\.\d+)?)\)\s+(?P<interface>\S+)\s+"
    r"(?P<id>[0-9A-Fa-f]+)#(?P<data>[0-9A-Fa-f]*)$"
)


@dataclass(frozen=True)
class CanFrame:
    received_at: datetime
    remote_timestamp: float
    interface: str
    can_id: int
    data: bytes
    raw_line: str


def parse_candump_line(line: str) -> CanFrame | None:
    line = line.strip()
    match = LINE_RE.match(line)
    if not match or len(match["data"]) % 2:
        return None
    return CanFrame(
        received_at=datetime.now().astimezone(),
        remote_timestamp=float(match["stamp"]),
        interface=match["interface"],
        can_id=int(match["id"], 16),
        data=bytes.fromhex(match["data"]),
        raw_line=line,
    )


class SshCanSource:
    def __init__(self, events: Queue):
        self.events = events
        self.client: Any | None = None
        self.channel = None
        self.stop_event = threading.Event()

    def start(self, host: str, port: int, username: str, password: str, key_filename: str, interface: str):
        self.stop()
        self.stop_event.clear()
        threading.Thread(
            target=self._run,
            args=(host, port, username, password, key_filename, interface),
            daemon=True,
        ).start()

    def _run(self, host, port, username, password, key_filename, interface):
        try:
            import paramiko

            client = paramiko.SSHClient()
            client.load_system_host_keys()
            # First-use keys are accepted with a visible warning; later changes are rejected.
            client.set_missing_host_key_policy(paramiko.WarningPolicy())
            client.connect(
                hostname=host, port=port, username=username,
                password=password or None, key_filename=key_filename or None,
                timeout=10, banner_timeout=10, auth_timeout=10,
            )
            self.client = client
            _stdin, stdout, stderr = client.exec_command(f"candump -L {interface}", get_pty=False)
            self.channel = stdout.channel
            self.events.put(("connected", None))
            while not self.stop_event.is_set():
                line = stdout.readline()
                if not line:
                    error = stderr.read().decode("utf-8", "replace").strip()
                    if not self.stop_event.is_set():
                        raise RuntimeError(error or "원격 candump가 종료되었습니다.")
                    break
                frame = parse_candump_line(line)
                if frame:
                    self.events.put(("frame", frame))
        except Exception as exc:
            if not self.stop_event.is_set():
                self.events.put(("error", str(exc)))
        finally:
            self._close()
            self.events.put(("disconnected", None))

    def _close(self):
        if self.channel:
            self.channel.close()
        if self.client:
            self.client.close()
        self.channel = self.client = None

    def stop(self):
        self.stop_event.set()
        self._close()

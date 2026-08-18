from __future__ import annotations

import csv
import json
import tkinter as tk
from datetime import datetime
from pathlib import Path
from queue import Empty, Queue
from tkinter import filedialog, messagebox, ttk

from can_source import CanFrame, SshCanSource
from protocol import MESSAGES, decode


BASE_DIR = Path(__file__).resolve().parent
SETTINGS_FILE = BASE_DIR / "settings.json"
DEFAULT_LOG_DIR = BASE_DIR / "logs"


class CanMonitorApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("A2Z Solati CAN Logging System")
        self.geometry("1100x720")
        self.minsize(900, 600)
        self.events = Queue()
        self.source = SshCanSource(self.events)
        self.raw_file = self.csv_file = self.csv_writer = None
        self.logging_started: datetime | None = None
        self.rows: dict[tuple[int, str], str] = {}
        self._build()
        self._load_settings()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(50, self._poll_events)

    def _build(self):
        connection = ttk.LabelFrame(self, text="Raspberry Pi 연결")
        connection.pack(fill="x", padx=10, pady=8)
        labels = (("Tailscale IP / 호스트", "host", 18), ("포트", "port", 6), ("사용자", "user", 10),
                  ("비밀번호", "password", 12), ("개인키 경로", "key", 24), ("CAN", "interface", 7))
        self.vars = {}
        for col, (label, name, width) in enumerate(labels):
            ttk.Label(connection, text=label).grid(row=0, column=col, padx=3, sticky="w")
            var = tk.StringVar()
            self.vars[name] = var
            ttk.Entry(connection, textvariable=var, width=width, show="*" if name == "password" else "").grid(row=1, column=col, padx=3)
        self.connect_btn = ttk.Button(connection, text="연결", command=self._connect)
        self.connect_btn.grid(row=1, column=len(labels), padx=6)
        self.disconnect_btn = ttk.Button(connection, text="연결 해제", command=self._disconnect, state="disabled")
        self.disconnect_btn.grid(row=1, column=len(labels) + 1, padx=3)

        controls = ttk.Frame(self)
        controls.pack(fill="x", padx=10, pady=4)
        self.connection_status = tk.StringVar(value="연결 안 됨")
        ttk.Label(controls, textvariable=self.connection_status).pack(side="left")
        self.log_btn = ttk.Button(controls, text="로깅 시작", command=self._start_logging, state="disabled")
        self.log_btn.pack(side="right", padx=4)
        self.stop_log_btn = ttk.Button(controls, text="로깅 종료", command=self._stop_logging, state="disabled")
        self.stop_log_btn.pack(side="right", padx=4)
        self.log_status = tk.StringVar(value="로깅 대기")
        ttk.Label(controls, textvariable=self.log_status).pack(side="right", padx=12)

        panes = ttk.Panedwindow(self, orient="vertical")
        panes.pack(fill="both", expand=True, padx=10, pady=8)
        self.command_tree = self._make_tree(panes, "명령 (A2Z → TREEZE / 0x103)")
        self.status_tree = self._make_tree(panes, "상태값 (TREEZE → A2Z / 0x203, 0x2A3)")
        self._populate_rows()

    def _make_tree(self, parent, title):
        frame = ttk.LabelFrame(parent, text=title)
        tree = ttk.Treeview(frame, columns=("id", "message", "signal", "value", "updated"), show="headings")
        for key, text, width in (("id", "CAN ID", 90), ("message", "메시지", 130), ("signal", "신호", 220),
                                 ("value", "현재값", 250), ("updated", "마지막 수신", 180)):
            tree.heading(key, text=text); tree.column(key, width=width, anchor="center")
        tree.pack(fill="both", expand=True)
        parent.add(frame, weight=1)
        return tree

    def _populate_rows(self):
        for can_id, message in MESSAGES.items():
            tree = self.command_tree if message.category == "명령" else self.status_tree
            for signal in message.signals:
                item = tree.insert("", "end", values=(f"0x{can_id:03X}", message.name, signal.name, "-", "-"))
                self.rows[(can_id, signal.name)] = item

    def _load_settings(self):
        defaults = {"host": "100.77.197.55", "port": "22", "user": "pi", "key": "", "interface": "can0"}
        try:
            defaults.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        for key, value in defaults.items():
            self.vars[key].set(value)

    def _save_settings(self):
        # Password is intentionally never written to disk.
        data = {key: var.get().strip() for key, var in self.vars.items() if key != "password"}
        SETTINGS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def _connect(self):
        host, user = self.vars["host"].get().strip(), self.vars["user"].get().strip()
        if not host or not user:
            messagebox.showwarning("입력 필요", "Tailscale IP(또는 호스트)와 사용자를 입력하세요."); return
        try: port = int(self.vars["port"].get())
        except ValueError:
            messagebox.showwarning("입력 오류", "SSH 포트는 숫자여야 합니다."); return
        self._save_settings()
        self.connection_status.set("연결 중...")
        self.connect_btn.configure(state="disabled")
        self.source.start(host, port, user, self.vars["password"].get(), self.vars["key"].get().strip(), self.vars["interface"].get().strip() or "can0")

    def _disconnect(self):
        self.source.stop()
        self._stop_logging(silent=True)

    def _poll_events(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "connected":
                    self.connection_status.set("연결됨 · 실시간 수신 중")
                    self.connect_btn.configure(state="disabled"); self.disconnect_btn.configure(state="normal"); self.log_btn.configure(state="normal")
                elif kind == "frame": self._handle_frame(payload)
                elif kind == "error": messagebox.showerror("연결/수신 오류", payload)
                elif kind == "disconnected":
                    self.connection_status.set("연결 안 됨")
                    self.connect_btn.configure(state="normal"); self.disconnect_btn.configure(state="disabled"); self.log_btn.configure(state="disabled")
                    self._stop_logging(silent=True)
        except Empty: pass
        self.after(50, self._poll_events)

    def _handle_frame(self, frame: CanFrame):
        values = decode(frame.can_id, frame.data)
        message = MESSAGES.get(frame.can_id)
        if message:
            tree = self.command_tree if message.category == "명령" else self.status_tree
            updated = frame.received_at.strftime("%H:%M:%S.%f")[:-3]
            for name, value in values.items():
                tree.set(self.rows[(frame.can_id, name)], "value", value)
                tree.set(self.rows[(frame.can_id, name)], "updated", updated)
        if self.raw_file:
            self.raw_file.write(frame.raw_line + "\n")
            for name, value in values.items():
                self.csv_writer.writerow((frame.received_at.isoformat(timespec="milliseconds"), f"0x{frame.can_id:03X}", message.name if message else "", frame.data.hex().upper(), name, value))

    def _start_logging(self):
        folder = filedialog.askdirectory(title="로그 저장 폴더", initialdir=str(DEFAULT_LOG_DIR))
        if not folder: return
        Path(folder).mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.raw_file = open(Path(folder) / f"can_{stamp}.log", "w", encoding="utf-8", buffering=1)
        self.csv_file = open(Path(folder) / f"can_{stamp}_decoded.csv", "w", encoding="utf-8-sig", newline="", buffering=1)
        self.csv_writer = csv.writer(self.csv_file)
        self.csv_writer.writerow(("PC 수신시각", "CAN ID", "메시지", "원본 데이터", "신호", "값"))
        self.logging_started = datetime.now(); self.log_status.set(f"로깅 중 · {folder}")
        self.log_btn.configure(state="disabled"); self.stop_log_btn.configure(state="normal")

    def _stop_logging(self, silent=False):
        if not self.raw_file: return
        self.raw_file.close(); self.csv_file.close()
        elapsed = datetime.now() - self.logging_started
        self.raw_file = self.csv_file = self.csv_writer = None
        self.log_status.set("로깅 종료")
        self.stop_log_btn.configure(state="disabled")
        if self.disconnect_btn["state"] == "normal": self.log_btn.configure(state="normal")
        if not silent: messagebox.showinfo("저장 완료", f"로그 저장을 완료했습니다.\n기록 시간: {elapsed}")

    def _on_close(self):
        self._stop_logging(silent=True); self.source.stop(); self.destroy()


if __name__ == "__main__":
    CanMonitorApp().mainloop()

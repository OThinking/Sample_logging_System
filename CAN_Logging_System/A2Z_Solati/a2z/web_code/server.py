from __future__ import annotations

import csv
import json
import os
import re
import sys
import threading
import webbrowser
from datetime import datetime
from pathlib import Path
from queue import Empty, Queue

import paramiko
import xlsxwriter
from flask import Flask, Response, jsonify, render_template, request

from protocol import PROJECTS, decode, schema


BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
DEFAULT_LOG_DIR = Path.home() / "Documents" / "CAN_Logging_System"
LINE_RE = re.compile(r"^\((\d+(?:\.\d+)?)\)\s+(\S+)\s+([0-9A-Fa-f]+)#([0-9A-Fa-f]*)$")
SAFE_INTERFACE = re.compile(r"^[A-Za-z0-9_.:-]+$")
app = Flask(__name__, template_folder=str(BUNDLE_DIR / "templates"), static_folder=str(BUNDLE_DIR / "static"))


class Monitor:
    def __init__(self):
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.client = self.channel = None
        self.status = "disconnected"
        self.error = ""
        self.subscribers: list[Queue] = []
        self.raw_file = self.csv_file = self.writer = None
        self.xlsx_book = self.xlsx_sheet = None
        self.xlsx_row = 0
        self.trc_file = None
        self.trc_start = None
        self.trc_index = 0
        self.log_paths: list[str] = []
        self.project_id = "a2z_solati"

    def publish(self, event: dict):
        with self.lock:
            queues = list(self.subscribers)
        for queue in queues:
            try: queue.put_nowait(event)
            except Exception: pass

    def connect(self, config: dict):
        if self.status in ("connecting", "connected"):
            raise ValueError("이미 연결되어 있습니다.")
        interface = config.get("interface", "can0").strip()
        project_id = config.get("project", "")
        if project_id not in PROJECTS:
            raise ValueError("프로젝트를 먼저 선택하세요.")
        if not SAFE_INTERFACE.fullmatch(interface):
            raise ValueError("CAN 인터페이스 이름이 올바르지 않습니다.")
        self.project_id = project_id
        self.stop_event.clear(); self.status = "connecting"; self.error = ""
        self.publish({"type": "status", "status": self.status})
        threading.Thread(target=self._reader, args=(config, interface), daemon=True).start()

    def _reader(self, config, interface):
        try:
            client = paramiko.SSHClient(); client.load_system_host_keys()
            client.set_missing_host_key_policy(paramiko.WarningPolicy())
            client.connect(config["host"], port=int(config.get("port", 22)), username=config["username"],
                           password=config.get("password") or None, key_filename=config.get("key_filename") or None,
                           timeout=10, auth_timeout=10, banner_timeout=10)
            self.client = client
            _, stdout, stderr = client.exec_command(f"candump -L {interface}")
            self.channel = stdout.channel; self.status = "connected"
            self.publish({"type": "status", "status": self.status})
            while not self.stop_event.is_set():
                line = stdout.readline()
                if not line:
                    if not self.stop_event.is_set():
                        detail = stderr.read().decode("utf-8", "replace").strip()
                        raise RuntimeError(detail or "원격 candump가 종료되었습니다.")
                    break
                self._frame(line.strip())
        except Exception as exc:
            if not self.stop_event.is_set():
                self.error = str(exc); self.publish({"type": "error", "message": self.error})
        finally:
            self._close_ssh(); self.status = "disconnected"
            self.publish({"type": "status", "status": self.status})

    def _frame(self, line):
        match = LINE_RE.match(line)
        if not match or len(match[4]) % 2: return
        can_id, data = int(match[3], 16), bytes.fromhex(match[4])
        now = datetime.now().astimezone(); signals = decode(self.project_id, can_id, data)
        messages = PROJECTS[self.project_id]["messages"]
        message = messages.get(can_id)
        event = {"type": "frame", "project": self.project_id, "time": now.isoformat(timespec="milliseconds"),
                 "remote_timestamp": float(match[1]), "can_id": can_id,
                 "can_id_text": f"0x{can_id:03X}", "data": data.hex().upper(),
                 "message": message.name if message else "", "signals": signals}
        with self.lock:
            if self.raw_file:
                self.raw_file.write(line + "\n")
                self.trc_index += 1
                offset_ms = (now - self.trc_start).total_seconds() * 1000
                id_text = f"{can_id:04X}" if can_id <= 0x7FF else f"{can_id:08X}"
                byte_text = " ".join(f"{byte:02X}" for byte in data)
                self.trc_file.write(
                    f"{self.trc_index:7d}) {offset_ms:12.1f} Rx {id_text} {len(data)} {byte_text}\r\n"
                )
                for signal in signals:
                    row = (event["time"], float(match[1]), event["can_id_text"], event["message"],
                           event["data"], signal["start"], signal["length"], signal["name"],
                           signal["raw"], signal["numeric"], signal["display"])
                    self.writer.writerow(row)
                    self.xlsx_row += 1
                    self.xlsx_sheet.write_row(self.xlsx_row, 0, row)
        self.publish(event)

    def disconnect(self):
        self.stop_event.set(); self.stop_logging(); self._close_ssh()

    def _close_ssh(self):
        if self.channel:
            try: self.channel.close()
            except Exception: pass
        if self.client:
            try: self.client.close()
            except Exception: pass
        self.channel = self.client = None

    def start_logging(self, folder: str):
        with self.lock:
            if self.raw_file: raise ValueError("이미 로깅 중입니다.")
            log_dir = Path(folder).expanduser()
            log_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            prefix = self.project_id
            raw_path = log_dir / f"{prefix}_{stamp}.log"
            csv_path = log_dir / f"{prefix}_{stamp}_decoded.csv"
            xlsx_path = log_dir / f"{prefix}_{stamp}_decoded_filtered.xlsx"
            trc_path = log_dir / f"{prefix}_{stamp}.trc"
            self.raw_file = raw_path.open("w", encoding="utf-8", buffering=1)
            self.csv_file = csv_path.open("w", encoding="utf-8-sig", newline="", buffering=1)
            self.writer = csv.writer(self.csv_file)
            headers = ("PC 수신시각", "Pi 타임스탬프", "CAN ID", "메시지", "데이터", "시작 bit", "길이", "신호", "Raw", "숫자값", "표시값")
            self.writer.writerow(headers)
            self.xlsx_book = xlsxwriter.Workbook(str(xlsx_path), {"constant_memory": True})
            self.xlsx_sheet = self.xlsx_book.add_worksheet("CAN 신호 데이터")
            header_format = self.xlsx_book.add_format({"bold": True, "bg_color": "#DCE6F1", "border": 1})
            self.xlsx_sheet.write_row(0, 0, headers, header_format)
            self.xlsx_sheet.freeze_panes(1, 0)
            for col, width in enumerate((26, 18, 10, 16, 20, 10, 8, 24, 12, 14, 24)):
                self.xlsx_sheet.set_column(col, col, width)
            self.xlsx_row = 0
            self.trc_start = datetime.now().astimezone()
            # PEAK $STARTTIME: days since 1899-12-30, expressed in local wall-clock time.
            local_start = self.trc_start.replace(tzinfo=None)
            excel_start = (local_start - datetime(1899, 12, 30)).total_seconds() / 86400
            self.trc_file = trc_path.open("w", encoding="ascii", newline="", buffering=1)
            trc_header = (
                ";$FILEVERSION=1.1\r\n"
                f";$STARTTIME={excel_start:.10f}\r\n"
                ";\r\n"
                f"; {trc_path.name}\r\n"
                f"; Start time: {local_start.strftime('%d.%m.%Y %H:%M:%S.%f')[:-3]}\r\n"
                "; Generated by A2Z CAN Web Monitor\r\n"
                ";\r\n"
                "; Message Number  Time Offset (ms)  Type  ID (hex)  DLC  Data Bytes (hex)\r\n"
            )
            self.trc_file.write(trc_header)
            self.trc_index = 0
            self.log_paths = [str(raw_path), str(csv_path), str(xlsx_path), str(trc_path)]
        self.publish({"type": "logging", "active": True, "paths": self.log_paths})
        return self.log_paths

    def stop_logging(self):
        with self.lock:
            if not self.raw_file: return self.log_paths
            self.raw_file.close(); self.csv_file.close()
            self.trc_file.close()
            # Excel 자동 필터의 '신호' 열에서 원하는 신호만 선택할 수 있다.
            self.xlsx_sheet.autofilter(0, 0, max(self.xlsx_row, 1), 10)
            self.xlsx_book.close()
            self.raw_file = self.csv_file = self.writer = None
            self.xlsx_book = self.xlsx_sheet = None
            self.trc_file = self.trc_start = None
        self.publish({"type": "logging", "active": False, "paths": self.log_paths})
        return self.log_paths


monitor = Monitor()


@app.get("/")
def index(): return render_template("index.html")


@app.get("/api/schema")
def api_schema():
    project_id = request.args.get("project", "")
    if project_id not in PROJECTS: return jsonify(error="알 수 없는 프로젝트"), 400
    return jsonify(schema(project_id))


@app.get("/api/projects")
def api_projects():
    return jsonify([{"id": key, "name": value["name"]} for key, value in PROJECTS.items()])


@app.post("/api/select-folder")
def api_select_folder():
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk(); root.withdraw(); root.attributes("-topmost", True)
    initial = request.get_json(silent=True) or {}
    initial_dir = initial.get("initial") or str(DEFAULT_LOG_DIR)
    folder = filedialog.askdirectory(title="CAN 로그 저장 폴더 선택", initialdir=initial_dir)
    root.destroy()
    return jsonify(folder=folder)


@app.get("/api/status")
def api_status():
    return jsonify(status=monitor.status, error=monitor.error, logging=bool(monitor.raw_file), paths=monitor.log_paths)


@app.post("/api/connect")
def api_connect():
    try: monitor.connect(request.get_json(force=True)); return jsonify(ok=True)
    except Exception as exc: return jsonify(ok=False, error=str(exc)), 400


@app.post("/api/disconnect")
def api_disconnect(): monitor.disconnect(); return jsonify(ok=True)


@app.post("/api/logging/start")
def api_log_start():
    try:
        data = request.get_json(silent=True) or {}
        return jsonify(ok=True, paths=monitor.start_logging(data.get("folder") or str(DEFAULT_LOG_DIR)))
    except Exception as exc: return jsonify(ok=False, error=str(exc)), 400


@app.post("/api/logging/stop")
def api_log_stop(): return jsonify(ok=True, paths=monitor.stop_logging())


@app.get("/api/events")
def events():
    queue = Queue(maxsize=1000)
    with monitor.lock: monitor.subscribers.append(queue)
    def stream():
        try:
            while True:
                try: event = queue.get(timeout=15); yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                except Empty: yield ": keepalive\n\n"
        finally:
            with monitor.lock:
                if queue in monitor.subscribers: monitor.subscribers.remove(queue)
    return Response(stream(), mimetype="text/event-stream", headers={"Cache-Control": "no-cache"})


if __name__ == "__main__":
    if not os.environ.get("CAN_LOGGER_NO_BROWSER"):
        threading.Timer(1, lambda: webbrowser.open("http://127.0.0.1:5000")).start()
    app.run(host="127.0.0.1", port=5000, threaded=True, use_reloader=False)

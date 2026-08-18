"""Decoder for docs/protocol/M25006_A2Z_SOLATI_CAN_Protocol.sym."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Signal:
    key: str
    name: str
    start: int
    length: int
    signed: bool = False
    factor: float = 1.0
    offset: float = 0.0
    unit: str = ""
    choices: dict[int, str] | None = None


@dataclass(frozen=True)
class Message:
    name: str
    category: str
    length: int
    signals: tuple[Signal, ...]


A2Z_MESSAGES = {
    0x103: Message("STR_CMD", "명령", 8, (
        Signal("angle_cmd", "조향각 명령", 0, 16, True, .1, unit="deg"),
        Signal("speed_cmd", "차속 명령", 16, 8, unit="km/h"),
        Signal("sas_init", "SAS 초기화", 40, 1, choices={0: "비활성", 1: "활성"}),
        Signal("auto_mode_cmd", "자율주행 모드 명령", 48, 2, choices={0: "수동", 1: "조향각 자동제어", 2: "차속제어(수동)"}),
        Signal("cmd_alive", "명령 Alive Count", 56, 4),
    )),
    0x203: Message("STR_INFO_1", "상태", 8, (
        Signal("torque", "조향 토크", 8, 12, factor=.01, offset=-20.47, unit="Nm"),
        Signal("angle", "조향각", 24, 16, True, .1, unit="deg"),
        Signal("accel", "가속 페달", 40, 8, factor=.392, unit="%"),
        Signal("wheel_speed", "휠 속도", 48, 16, factor=.01, unit="km/h"),
    )),
    0x2A3: Message("STR_INFO_2", "상태", 7, (
        Signal("auto_mode", "자율주행 모드", 0, 8, choices={0: "수동", 1: "자동주행"}),
        Signal("takeover", "Takeover", 8, 8, choices={0: "No override", 1: "Override"}),
        Signal("mdps", "MDPS 상태", 16, 4, choices={3: "수동", 5: "자동", 7: "Takeover"}),
        Signal("velocity", "조향 속도", 24, 16, factor=4, unit="deg/s"),
        Signal("info_alive", "상태 Alive Count", 48, 4),
    )),
}

SENIOR_MESSAGES = {
    0x300: Message("HLC_STR_CMD", "명령", 8, (
        Signal("sim_mode", "Simulator 모드", 0, 8, choices={0: "Manual", 1: "Position(Auto)"}),
        Signal("ff_cmd", "Force Feedback 명령", 8, 8, choices={0: "Treeze", 1: "User"}),
        Signal("center_cal_cmd", "Center Calibration 명령", 16, 8, choices={0: "Don't care", 1: "Encoder 초기화"}),
        Signal("target_angle", "목표 조향각", 24, 16, True, .1, unit="deg"),
        Signal("takeover_threshold", "Takeover 토크 임계값", 40, 16),
        Signal("takeover_reset", "Takeover Reset", 56, 8, choices={0: "None", 1: "Reset"}),
    )),
    0x310: Message("HLC_STR_PARAM", "명령", 3, (
        Signal("gain", "Force Feedback Gain", 0, 8),
        Signal("damper", "Force Feedback Damper", 8, 8),
        Signal("spring", "Force Feedback Spring", 16, 8),
    )),
    0x320: Message("HLC_SPD_CMD", "명령", 2, (
        Signal("vehicle_speed", "차량 속도", 0, 16, factor=.1, unit="km/h"),
    )),
    0x400: Message("HLC_COMM_STAT", "명령", 1, (
        Signal("hlc_alive", "HLC Alive Count", 0, 8),
    )),
    0x600: Message("LLC_STR_STAT", "상태", 7, (
        Signal("str_mode", "조향 모드", 0, 8, choices={0: "Manual", 1: "Position(Auto)"}),
        Signal("ff_status", "Force Feedback 상태", 8, 8, choices={0: "Treeze", 1: "User"}),
        Signal("center_cal_status", "Center Calibration 상태", 16, 8, choices={0: "Don't care", 1: "초기화"}),
        Signal("str_angle", "현재 조향각", 24, 16, True, .1, unit="deg"),
        Signal("str_torque", "현재 조향 토크", 40, 16, True, .1),
    )),
    0x610: Message("LLC_PEDAL_STAT", "상태", 2, (
        Signal("accel_pedal", "가속 페달", 0, 8, unit="%"),
        Signal("brake_pedal", "브레이크 페달", 8, 8, unit="%"),
    )),
    0x620: Message("LLC_SFT_STAT", "상태", 2, (
        Signal("gear", "기어", 0, 8, choices={0: "P", 1: "R", 2: "N", 3: "D"}),
        Signal("parking_brake", "주차 브레이크", 8, 8, choices={0: "OFF", 1: "ON"}),
    )),
    0x630: Message("LLC_BCM_STAT", "상태", 7, (
        Signal("lamp", "Lamp", 0, 4, choices={0: "OFF", 1: "Auto", 2: "Tail", 3: "Head"}),
        Signal("high_beam", "High Beam", 4, 4, choices={0: "OFF", 1: "Pull", 2: "Push"}),
        Signal("right_turn", "우측 방향지시등", 8, 4, choices={0: "OFF", 1: "Half", 2: "Full"}),
        Signal("left_turn", "좌측 방향지시등", 12, 4, choices={0: "OFF", 1: "Half", 2: "Full"}),
        Signal("hazard", "비상등", 16, 8, choices={0: "OFF", 1: "ON"}),
        Signal("seatbelt", "안전벨트", 24, 8, choices={0: "OFF", 1: "ON"}),
        Signal("wiper", "와이퍼", 32, 8, choices={0: "OFF", 1: "MIST", 2: "INT", 3: "LOW", 4: "HIGH"}),
        Signal("start_button", "시동 버튼", 40, 8, choices={0: "OFF", 1: "ON"}),
        Signal("wiper_sens", "와이퍼 감도", 48, 8, choices={1: "VOL1", 2: "VOL2", 3: "VOL3", 4: "VOL4", 5: "VOL5"}),
    )),
    0x640: Message("LLC_STR_BTN_STAT", "상태", 2, (
        Signal("str_button", "스티어링 휠 버튼 AI", 0, 16),
    )),
    0x700: Message("LLC_COMM_STAT", "상태", 5, (
        Signal("comm_hlc", "HLC 통신", 0, 8, choices={0: "Error", 1: "Normal"}),
        Signal("comm_str", "조향 통신", 8, 8, choices={0: "Error", 1: "Normal"}),
        Signal("comm_pedal", "페달 통신", 16, 8, choices={0: "Error", 1: "Normal"}),
        Signal("comm_switch", "스위치 통신", 24, 8, choices={0: "Error", 1: "Normal"}),
        Signal("comm_vmu", "VMU 통신", 32, 8, choices={0: "Error", 1: "Normal"}),
    )),
}

PROJECTS = {
    "a2z_solati": {"name": "A2Z Solati", "messages": A2Z_MESSAGES},
    "senior_simulator": {"name": "고령자 Simulator", "messages": SENIOR_MESSAGES},
}


def decode(project_id: str, can_id: int, data: bytes) -> list[dict]:
    message = PROJECTS[project_id]["messages"].get(can_id)
    if not message or len(data) < message.length:
        return []
    packed = int.from_bytes(data, "little")
    result = []
    for signal in message.signals:
        raw = (packed >> signal.start) & ((1 << signal.length) - 1)
        if signal.signed and raw & (1 << (signal.length - 1)):
            raw -= 1 << signal.length
        numeric = raw * signal.factor + signal.offset
        display = signal.choices.get(raw, f"알 수 없음 ({raw})") if signal.choices else f"{numeric:g}{(' ' + signal.unit) if signal.unit else ''}"
        result.append({"key": signal.key, "name": signal.name, "start": signal.start,
                       "length": signal.length, "raw": raw, "numeric": numeric,
                       "display": display, "unit": signal.unit})
    return result


def schema(project_id: str) -> list[dict]:
    messages = PROJECTS[project_id]["messages"]
    return [{"can_id": can_id, "can_id_text": f"0x{can_id:03X}", "name": msg.name,
             "category": msg.category, "length": msg.length,
             "signals": [{"key": s.key, "name": s.name, "start": s.start,
                          "length": s.length, "unit": s.unit} for s in sorted(msg.signals, key=lambda x: x.start)]}
            for can_id, msg in sorted(messages.items())]

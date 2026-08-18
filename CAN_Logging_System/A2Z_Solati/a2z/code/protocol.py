"""A2Z Solati CAN protocol decoder.

Bit numbering follows the Intel/little-endian layout used by the supplied .sym file.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Signal:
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


MESSAGES: dict[int, Message] = {
    0x103: Message("STR_CMD", "명령", 8, (
        Signal("조향각 명령", 0, 16, True, 0.1, unit="deg"),
        Signal("차속 명령", 16, 8, unit="km/h"),
        Signal("SAS 초기화", 40, 1, choices={0: "비활성", 1: "활성"}),
        Signal("자율주행 모드 명령", 48, 2, choices={0: "수동", 1: "조향각 자동제어", 2: "차속제어(수동)"}),
        Signal("명령 Alive Count", 56, 4),
    )),
    0x203: Message("STR_INFO_1", "상태", 8, (
        Signal("조향 토크", 8, 12, factor=0.01, offset=-20.47, unit="Nm"),
        Signal("조향각", 24, 16, True, 0.1, unit="deg"),
        Signal("가속 페달", 40, 8, factor=0.392, unit="%"),
        Signal("휠 속도", 48, 16, factor=0.01, unit="km/h"),
    )),
    0x2A3: Message("STR_INFO_2", "상태", 7, (
        Signal("자율주행 모드", 0, 8, choices={0: "수동", 1: "자동주행"}),
        Signal("Takeover", 8, 8, choices={0: "No override", 1: "Override"}),
        Signal("MDPS 상태", 16, 4, choices={3: "수동", 5: "자동", 7: "Takeover"}),
        Signal("조향 속도", 24, 16, factor=4, unit="deg/s"),
        Signal("상태 Alive Count", 48, 4),
    )),
}


def _raw_signal(data: bytes, signal: Signal) -> int:
    value = (int.from_bytes(data, "little") >> signal.start) & ((1 << signal.length) - 1)
    if signal.signed and value & (1 << (signal.length - 1)):
        value -= 1 << signal.length
    return value


def decode(can_id: int, data: bytes) -> dict[str, str]:
    message = MESSAGES.get(can_id)
    if message is None or len(data) < message.length:
        return {}
    decoded: dict[str, str] = {}
    for signal in message.signals:
        raw = _raw_signal(data, signal)
        if signal.choices is not None:
            text = signal.choices.get(raw, f"알 수 없음 ({raw})")
        else:
            value = raw * signal.factor + signal.offset
            text = f"{value:g}" + (f" {signal.unit}" if signal.unit else "")
        decoded[signal.name] = text
    return decoded

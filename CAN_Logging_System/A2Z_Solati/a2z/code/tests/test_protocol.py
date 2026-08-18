import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

from can_source import parse_candump_line
from protocol import decode


def test_parse_candump_log_format():
    frame = parse_candump_line("(1700000000.123456) can0 103#E80332000000010A")
    assert frame is not None
    assert frame.can_id == 0x103
    assert frame.data.hex() == "e80332000000010a"


def test_decode_command_little_endian_and_signed():
    result = decode(0x103, bytes.fromhex("18FC32000001010A"))
    assert result["조향각 명령"] == "-100 deg"
    assert result["차속 명령"] == "50 km/h"
    assert result["SAS 초기화"] == "활성"
    assert result["자율주행 모드 명령"] == "조향각 자동제어"
    assert result["명령 Alive Count"] == "10"


def test_rejects_short_message():
    assert decode(0x203, b"\x00") == {}

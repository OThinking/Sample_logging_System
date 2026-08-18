import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from protocol import decode, schema


def test_command_decode_and_bit_order():
    values = decode("a2z_solati", 0x103, bytes.fromhex("18FC32000001010A"))
    assert values[0]["display"] == "-100 deg"
    assert values[1]["display"] == "50 km/h"
    assert [x["start"] for x in schema("a2z_solati")[0]["signals"]] == [0, 16, 40, 48, 56]


def test_senior_simulator_signed_and_schema():
    values = decode("senior_simulator", 0x600, bytes.fromhex("01010018FC6400"))
    assert values[3]["display"] == "-100 deg"
    assert values[4]["display"] == "10"
    ids = [message["can_id"] for message in schema("senior_simulator")]
    assert ids == [0x300, 0x310, 0x320, 0x400, 0x600, 0x610, 0x620, 0x630, 0x640, 0x700]

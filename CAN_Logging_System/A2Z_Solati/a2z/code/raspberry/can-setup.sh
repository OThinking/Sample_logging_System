#!/bin/sh
set -eu
ip link set can0 down 2>/dev/null || true
ip link set can0 type can bitrate "${CAN_BITRATE:-500000}" restart-ms 100
ip link set can0 up

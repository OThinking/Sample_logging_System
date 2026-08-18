#!/bin/sh
set -eu
LOG_DIR="${CAN_LOG_DIR:-/var/log/can}"
mkdir -p "$LOG_DIR"
exec candump -L can0 >> "$LOG_DIR/can-$(date +%Y%m%d_%H%M%S).log"

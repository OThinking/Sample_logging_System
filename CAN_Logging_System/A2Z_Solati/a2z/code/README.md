# A2Z Solati CAN Logging System

사무실 Windows PC에서 Tailscale을 통해 Raspberry Pi의 `candump` 스트림을 실시간 표시하고, 사용자가 선택한 구간을 로컬 파일로 저장합니다. 원격 CAN에는 송신하지 않는 읽기 전용 프로그램입니다.

## 사무실 PC 실행

Python 3.10 이상을 설치한 뒤 PowerShell에서 다음을 실행합니다.

```powershell
cd A2Z_Solati\a2z\code
python -m pip install -r requirements.txt
python app.py
```

또는 설치 후 `run.bat`을 실행합니다. 현재 장비에 맞춰 Tailscale IP `100.77.197.55`, SSH 사용자 `pi`, CAN 인터페이스 `can0`가 기본 입력되어 있습니다. 비밀번호는 실행할 때 입력하며 메모리에만 존재하고 `settings.json`에는 저장되지 않습니다. 개인키 인증을 권장합니다.

SSH 연결 오류에 `No module named 'paramiko'`가 표시되면 위의 `pip install` 명령을 먼저 실행해야 합니다.

연결 중에는 항상 모니터링하며, **로깅 시작**부터 **로깅 종료** 사이 프레임만 선택한 폴더에 다음 두 파일로 저장합니다.

- `can_YYYYMMDD_HHMMSS.log`: `candump -L` 호환 원본
- `can_YYYYMMDD_HHMMSS_decoded.csv`: Excel에서 열 수 있는 신호별 디코딩 값

## Raspberry Pi 자동 CAN 설정/로깅

먼저 실제 장비의 CAN bitrate를 확인하십시오. 제공 파일은 `500000 bit/s`가 기본값입니다. Raspberry Pi에서 `can-utils`가 필요합니다.

```bash
sudo apt update
sudo apt install -y can-utils
sudo install -m 755 raspberry/can-setup.sh /usr/local/sbin/can-setup.sh
sudo install -m 755 raspberry/can-autolog.sh /usr/local/sbin/can-autolog.sh
sudo install -m 644 raspberry/can-interface.service /etc/systemd/system/can-interface.service
sudo install -m 644 raspberry/can-autolog.service /etc/systemd/system/can-autolog.service
sudo systemctl daemon-reload
sudo systemctl enable --now can-interface.service can-autolog.service
```

bitrate가 다르면 `can-interface.service`의 `CAN_BITRATE`를 수정합니다. 로그는 기본적으로 `/var/log/can`에 쌓이므로 저장공간 보호를 위한 logrotate 설정을 운영 전에 추가해야 합니다.

확인 명령:

```bash
systemctl status can-interface.service can-autolog.service
ip -details link show can0
tail -f /var/log/can/can-*.log
```

## 적용한 프로토콜

`docs/protocol/M25006_A2Z_SOLATI_CAN_Protocol.sym`과 Excel 문서를 기준으로 Intel(little-endian) 비트 순서를 적용했습니다.

- 명령: `0x103 STR_CMD`
- 상태: `0x203 STR_INFO_1`, `0x2A3 STR_INFO_2`

실차 검증 시 특히 `0x2A3 조향 속도`의 factor `4`와 CAN bitrate를 확인하십시오.

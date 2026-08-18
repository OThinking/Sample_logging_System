# CAN Logging System Web Monitor

기존 데스크톱 앱과 별개인 브라우저 기반 모니터링·구간 로깅 프로그램입니다. 시작 화면에서 `A2Z Solati` 또는 `고령자 Simulator`를 선택합니다.

## 실행

```powershell
cd C:\Treeze_VC_GitHub\CAN_Logging_System\A2Z_Solati\a2z\web_code
python -m pip install -r requirements.txt
python server.py
```

또는 의존성 설치 후 `run_web.bat`을 더블클릭합니다. 브라우저가 `http://127.0.0.1:5000`으로 자동 실행됩니다. 서버는 사무실 PC 내부에서만 접근할 수 있도록 localhost에만 바인딩됩니다.

1. 시작 화면에서 프로젝트를 선택합니다.
2. Raspberry Pi 비밀번호를 입력하고 **연결**을 누릅니다.
3. CAN ID별 표에서 값과 마지막 수신 시각을 확인합니다. 신호는 시작 bit 오름차순입니다.
4. 원하는 신호 행을 클릭하면 그래프에 추가됩니다. 다시 클릭하면 제거됩니다.
5. **저장 폴더 선택**으로 원하는 위치를 지정한 후 로깅합니다. 지정하지 않으면 `문서\CAN_Logging_System`에 다음 네 파일이 저장됩니다.

   - 원본 CAN `.log`
   - 디코딩 데이터 `.csv`
   - 자동 필터가 적용된 `_decoded_filtered.xlsx`
   - PEAK PCAN-View/PCAN-Explorer용 `.trc` (TRC 1.1, Classic CAN)

Excel 파일을 열고 `신호` 열 머리글의 ▼를 누른 다음 `(모두 선택)`을 해제하고 원하는 신호만 선택하면 해당 신호 데이터만 볼 수 있습니다. 첫 행은 스크롤해도 유지됩니다.

TRC는 로거 관점에서 모든 프레임을 `Rx`로 기록하며, 0.1 ms 단위 시간 오프셋과 CRLF 줄바꿈을 사용합니다. CAN FD가 아닌 현재 500 kbit/s Classic CAN 구성에 맞춘 형식입니다.

비밀번호는 브라우저나 서버 설정 파일에 저장하지 않습니다. 이 웹 서버를 외부 주소(`0.0.0.0`)에 공개하지 마십시오.

## 다른 Windows PC에 배포

`build_exe.bat`을 실행하면 `dist\CAN_Logging_System.exe`가 생성됩니다. 이 단일 파일은 Python을 별도로 설치하지 않은 Windows PC에서도 실행할 수 있습니다. 대상 PC에는 Tailscale 연결과 Raspberry Pi로 향하는 SSH 접근 권한이 필요합니다. Windows Defender/백신에서 서명되지 않은 사내 실행파일 경고가 나타날 수 있습니다.

고령자 Simulator 프로토콜은 `.sym`을 기준으로 했습니다. Excel과 충돌하는 `0x630`의 Wiper Sensitivity는 bit 48/DLC 7, `0x700`은 DLC 5, `0x600` Torque factor는 0.1로 적용했습니다.

### Git 소스 방식(보안 프로그램이 EXE를 차단하는 경우)

저장소를 clone/pull한 뒤 `A2Z_Solati\a2z\web_code\setup_and_run.bat`을 실행합니다. 처음 실행할 때 `.venv` 가상환경과 패키지를 자동으로 준비하고, 이후 웹 프로그램을 실행합니다. 대상 PC에는 다음 항목이 필요합니다.

- 64-bit Python 3.10 이상 (`Add Python to PATH` 활성화)
- Git
- Tailscale 및 Raspberry Pi 접근 권한
- 최초 패키지 설치를 위한 인터넷/PyPI 접근

보안 프로그램이 `.bat`, `python.exe`, 로컬 웹 서버 또는 PyPI 다운로드도 제한할 수 있으므로, 회사 정책에 해당하면 보안 담당자에게 저장소 경로와 Python 실행에 대한 승인을 요청해야 합니다. 보안 프로그램을 우회하거나 비활성화하지 마십시오.

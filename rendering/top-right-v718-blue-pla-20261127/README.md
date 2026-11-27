# Maru60 Top-Right (`v7.18-council-refined`) — Blue PLA Matte (AMS Slot 4)

2026-11-27, 사용자 요청에 따라 **본 출력 상판 오른쪽 (`RightHalf · v7.18-council-refined`)**을 **Bambu PLA Matte Blue (`#0078BF`, `GFA01`, AMS 4번 슬롯)**으로 슬라이싱·검증한 뒤 Bambu Lab X2D(`192.168.0.13`, SN `20P4BJ682000371`)에 전송하고 출력을 시작했습니다.

## 슬라이싱 & 형상 요약

| 항목 | 값 |
| --- | --- |
| 모델 | `build/6095-trimode/luban32-canot-inserts/topcase/maru60-hhkb-right-plate.3mf` (`v7.18-council-refined`, 상단 균일 허니콤 유지) |
| 슬라이서 | Bambu Studio `02.08.02.61` (`printer_model_id=N6`) |
| 필라멘트 | Bambu PLA Matte Blue (`#0078BF`, `GFA01`, `220°C / 55°C`), AMS 4번 (`ams_id=0, slot_id=3`, 사전 점검 잔량 `51%`) |
| 외벽 마감 | 외곽 3면 E-white 퍼지 스킨 (`0.10 mm` / `0.20 mm`, `outside=false`), 접합면·뒷면 랩 직선 (`ptp 0.0000 mm`, `arc_segs=0`) |
| Z-seam 제어 | `paint_seam` enforcer(뒷면 우측 외곽 `R4.85` 코너) + blocker(접합면), 126레이어 전체 위반 `0건` |
| 예상 시간 / 무게 | **4시간 2분 (242분)** / **85.79 g** / **126레이어** |
| 출력 파일 | `maru60-top-right-v718-blue-pla-ewhite.gcode.3mf` (`3,663,649 bytes`, `sha256: 03f7d72d2f09a688f157de908eca509688bedac8569fb30b3920db992e0d526a`) |

## 전송 및 출력 시작 검증

- **전송 경로:** `/userdata/model/history/maru60-top-right-v718-blue-pla-ewhite.gcode_03f7d72d2f.3mf`
- **왕복 검증:** 업로드 후 eMMC에서 다시 내려받아 바이트 단위 SHA256 일치 확인 (`transfer-verification.json`)
- **단일 시작:** 중복 방지 영수증(`print-start-receipt.json`) 선행 생성 후 MQTT `project_file` 1회 전송 (`result: SUCCESS`, `err_code: 0`)
- **사후 독립 상태 확인 (`post-start-status.json`):** `gcode_state: RUNNING`, `subtask_name: maru60-top-right-v718-blue-pla-ewhite`, `mc_remaining_time: 241`, `total_layer_num: 126`, `bed_temper: 50.0 -> 55.0°C`, `print_error: 0`
- **상태 범위:** 출력 시작 및 `RUNNING` 진입까지만 확인했으며, 출력 완료 및 실물 조립 검증은 아직 수행하지 않았습니다.

## 파일 목록

- `maru60-top-right-v718-blue-pla-ewhite.gcode.3mf` — 검증·전송된 슬라이스 파일
- `slice_and_validate.py` — 슬라이싱 및 G-code 검증 스크립트
- `slice-validation.json` — 슬라이싱·G-code 검증 결과
- `dispatch_print.py` — 사전 점검·전송 검증·단일 출력 시작·사후 확인 스크립트
- `transfer-verification.json` — eMMC 업로드 및 왕복 SHA256 검증 기록
- `print-start-receipt.json` — 단일 출력 시작 영수증
- `post-start-status.json` — 시작 후 독립 읽기 전용 상태 확인 기록

# Maru60 Bottom-Right — Blue PLA Matte + Dual-Nozzle Support For PLA (`GFS02`)

2026-11-27, 최신 검증 하판 오른쪽(포트 없는 쪽, `BottomRight` — `6095-trimode / luban32 / CANOT M2 인서트 / 배터리 홈 없음`)을 **Bambu Lab X2D 듀얼 노즐(주 노즐 PLA Matte Blue + 보조 노즐 Bambu Support For PLA)**으로 오프라인 슬라이싱·검증했습니다. (프린터 전송·출력 시작 전)

## 듀얼 노즐 & 슬라이싱 요약

| 항목 | 값 |
| --- | --- |
| 모델 | `build/6095-trimode/luban32-canot-inserts/no-battery-bay/bottomcase/maru60-hhkb-bottomcase-right.3mf` |
| 프린터 / 슬라이서 | Bambu Lab X2D (`N6`, 0.4 mm × 2, Textured PEI Plate) · Bambu Studio `02.08.02.61` |
| **주 노즐 (Extruder 1, Direct Drive)** | **Bambu PLA Matte Blue (`#0078BF`, `GFA01`, AMS 4번)** — 본체 + 서포트 베이스 (`88.34 g`, 노즐 `220°C` / 베드 `55°C`) |
| **보조 노즐 (Extruder 2, Bowden)** | **Bambu Support For PLA (`#FFFFFF`, `GFS02`, 외부 스풀)** — 서포트 인터페이스 전용 (`4.85 g`, 노즐 `220°C` / 베드 `55°C`) |
| **서포트 설정** | `normal(manual)` · `snug` · `build_plate_only=1` · **Z-gap `0.00 mm`** · **인터페이스 2층 (`spacing 0.00 mm`, rectilinear 100% 솔리드)** · XY 간격 `0.35 mm` · `independent_support_layer_height=0` · `flush_into_support=0` |
| **서포트 페인팅 범위** | ① 바깥쪽 6° 돌출 스텝 (`1,829.1 mm²`) + ② 바닥 무게추 리세스 천장 (`1,971.7 mm²`). 도브테일 소켓·범폰 포켓(`290.1 mm²`)·인서트/나사 홀은 서포트 제외 |
| 본체 구조 | 레이어 `0.20 mm` (총 `112`층), 벽 `4`줄, Gyroid 인필 `20%`, 바닥 `6`층 / 상면 `5`층, `no_brim`, 코끼리발 보정 `0.06 mm` |
| 프라임 타워 | 활성 (`width 35 mm`, brim `3 mm`, `X=180..212, Y=210..239` — 모델과 `25.9 mm` 이격, 보조 노즐 영역 `X >= 20.5 mm` 준수, 60층에서 자동 종료) |
| **예상 시간 / 무게** | **3시간 20분 (`12,018초`)** / 총 **`93.20 g`** (Blue PLA `88.34 g` + Support For PLA `4.85 g`), 노즐 전환 `62`회, AMS 교체 `0`회 |
| 출력 파일 | [maru60-bottom-right-blue-pla-dual-support.gcode.3mf](maru60-bottom-right-blue-pla-dual-support.gcode.3mf) (`sha256: 6b25ead2f5418846730541d2c1deb216354d4addf25cfb722eeb4e401780b027`) |

## G-code 검증 결과

- `SLICE_VALIDATED`, 경고 `0`건, `outside=false`, `printer_model_id=N6`, `extruder_type="0 1"`, `filament_maps="1 2"`.
- 보조 노즐(`T1`) 압출 범위 `X = 39.27..237.23 mm` (X2D 보조 노즐 도달 범위 `20.5..256.0 mm` 준수), `T1`은 오직 `Support interface` + `Prime tower`에만 사용(`Z = 0.2..12.0 mm`, 0~59층). 60~111층은 주 노즐(`T0`) 단독 진행.
- 무게추 리세스 천장 아래 `Z = 2.20, 2.40 mm` 정확히 2층 `T1` 솔리드 서포트 인터페이스 + `Z = 2.60 mm` `T0` 밀착(`Z-gap = 0`) 확인.

![G-code 레이어별 툴패스 검증](toolpath-preview.png)

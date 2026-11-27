# 상판 좌·우 — LUBAN32 라운드 포켓 + 후면 도브테일·반턱(`v7.18`) + White PLA Matte E-white

2026-11-26, [build_topcase_draft.py](../../build_topcase_draft.py)와 [verify_topcase.py](../../verify_topcase.py)에
상판 개선 및 Council 1·2 1라운드 피드백을 반영하고, 3개 빌드 변형(`luban32-canot-inserts`, `canot-inserts`, `stock`) 전체 CAD 검증(`ALL_PASSED`)과 회귀 테스트 16개를 통과한 형상으로 슬라이싱했다.

1. **LUBAN 32 mm 전용 라운드 포켓:** 정품 CNC 반달 홈 제거, 폭 `23.6 mm`, 안쪽 `R1.2`, 입구 개구부 기준 `R1.0` 라운드 + `orange_cut_poly_p` 동기화 + 네이티브 미세 레이어 구간 `Z 4.80–10.00 mm` 내보내기.
2. **후면 베젤 결합 보강 (`v7.18-council-refined`):** 분할선을 `BL` 포켓 중앙(`X = 53.10`)에서 옆 `9.69 mm` 풀두께 통블록(`X = 28.00`)으로 이동해 **45° 무서포트 훅 도브테일(`5.0 mm` 돌출, 개구부 측 벽두께 `1.81 mm`) + 풀높이 스커트 반턱(`7.5 mm` 겹침)**을 적용하고, `BL` 볼캐치 포켓을 통짜로 유지했다. 외관 기준면(`X = 28.0`)과 훅 경사면은 `0.00 mm` 기준을 유지하되, 내부 비기준 끝면(`+0.15 mm`)과 `LeftHalf` 내부 반턱면(`0.06 mm`)에 숨은 조립 공차를 주었다.
3. **Council 2 반영 사항:** 균일 팜레스트 허니콤 패턴 유지(컷 깊이 `2.25 mm`로 정리), Row-3 외곽 개구부 코너 `R0.5` 완화, 전면·후면 피팅 쿠폰 확장(`FrontJoint` `Y=0..92`, `BackSeamRight` `X=27..71` 통짜 `BL` 포함), 슬라이서 프로파일 정교화(브림 제거, 코끼리발 보정 `0.06 mm`, 바닥 쉘 `6`층, Z-심 `paint_seam`으로 후면 외곽 R4.85 퍼지 코너 유도).

하판은 변경이 없으며(조립 시 상판 안쪽으로 들어가므로 퍼지 스킨 미적용),
[기존 검토 하판](../final-6095-luban32-inserts-20261117/slicing-review-20261117/README.md)과 그대로 결합된다.
프린터 조회·전송·출력 시작은 하지 않았다.

- [전체 묶음 ZIP (G-code 3MF 2개 + 원본 형상 3MF 2개 + 검증 리포트)](maru60-top-luban32-round-white-pla-ewhite-20261126.zip)
- [검증 결과 및 SHA256](validation.json)

| 부품 | 재료 | 예상 시간 | 사용량 | 레이어 | 페인팅 외벽 | 슬라이싱 파일 |
| --- | --- | --- | --- | --- | --- | --- |
| 상판 왼쪽 | PLA Matte 화이트 | 4시간 13분 | 91.28 g | 126 | 122면 (8,463 mm²) | [maru60-top-left-luban32-round-white-pla-ewhite.gcode.3mf](top-left/maru60-top-left-luban32-round-white-pla-ewhite.gcode.3mf) |
| 상판 오른쪽 | PLA Matte 화이트 | 4시간 2분 | 85.79 g | 126 | 172면 (7,318 mm²) | [maru60-top-right-luban32-round-white-pla-ewhite.gcode.3mf](top-right/maru60-top-right-luban32-round-white-pla-ewhite.gcode.3mf) |

합계 **8시간 15분 / 177.07 g**. (형상 원본 3MF: [maru60-top-left.3mf](maru60-top-left.3mf), [maru60-top-right.3mf](maru60-top-right.3mf))

## 확정 설정

- **형상:** `6095-trimode` / `luban32` 라운드 포켓 / `CANOT M2 OD3.5 × L3` 인서트 8개 / `v7.18` 4도브테일 + 후면 스커트 반턱(`0.15 / 0.06 mm` 숨은 공차) / 가스켓 홈 4.80 mm 대응.
- **프린터 / 필라멘트:** `Bambu Lab X2D (N6)` · 0.4 mm Standard · `Textured PEI Plate` · `Bambu PLA Matte` 화이트 (`#FFFFFF`, 220°C / 55°C).
- **공정:** 기본 0.20 mm + `Z 4.8–10.0 mm` 구간 `0.10 mm`, 벽 4줄, gyroid 20%, 바닥 6층 / 상면 5층, 브림 없음(`no_brim`), 코끼리발 보정 `0.06 mm`, Z-심 `aligned + paint_seam`(후면 외곽 R4.85 퍼지 코너 유도 + 분할면 차단), 외벽 45 mm/s, 서포트 없음.
- **퍼지 스킨 (외벽 4면 한정):** `fuzzy_skin = none (allow paint)` · `paint_fuzzy_skin="4"` · `Perlin` · `0.2 / 0.10 / 0.6 mm` · 첫 레이어 제외 (`ymax - 0.8 mm` 조건으로 내부 반턱면 완전 제외, 삼각형 단위 마스크 일치 검증).

## 검증 요약

- `maru60.pipeline` (`luban32 --inserts`, `stock --inserts`, `stock` 3개 변형 모두): 상판·하판 `ALL_PASSED` (전면 3개 + 후면 도브테일·반턱 글루 라인 `0.199 mm` / `BackSeamHook` `0.141 mm`, 훅 벽두께 `1.81 mm`, 후면 단독 X 인장 잠금·Z-스톱 통과, 플로팅·오버행 0).
- 회귀 테스트(`test_luban_catches`, `test_strike_inserts`, `test_stock_catch_alignment`, `test_housing_workflow`, `test_export_provenance`): **16/16 통과**.
- G-code 검증 (`require_verified()`로 상·하판 영수증 해시 대조 후 수행): `printer_model_id = N6`, `outside = false`, 256×256 베드 내 경로, `Z 4.8–10.0 mm` `0.10 mm` 세분 레이어, MD5 일치, 슬라이스 리포트 경고 0건 *(CLI stdout의 일반 `ZFiller` 디버그 로그는 별도)*.
- 월드 좌표 역변환 G-code 실측 직선성·Z-심 검증: 바깥 4면 외벽 `ptp ≈ 0.24–0.30 mm` (`std ≈ 0.051–0.057 mm`), 전면 분할면(`90.8 mm`)·후면 분할면(`10.6 mm`)·후면 반턱면(`Z=12, 18 mm`, `7.50 / 7.65 mm`) 모두 직선 `G1`(`G2/G3` 아크 0건, `ptp = 0.0000 mm`, 짧은 퍼지 세그먼트 0개), 전 126레이어 주 외벽 Z-심 분할면/반턱 모서리 침범 `0건`(후면 외곽 R4.85 퍼지 코너로 유도).

## 재현

```sh
uv run python -m maru60.pipeline --board 6095-trimode --catches luban32 --inserts --no-battery-bay
uv run python rendering/top-luban32-round-ewhite-20261126/slice_and_validate.py
```

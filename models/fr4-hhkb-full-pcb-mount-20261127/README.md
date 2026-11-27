# Maru60 HHKB 1.6 mm FR4 보강판 — Full PCB-Mount (JLCPCB용)

2026-11-27, 사용자 요청(`1u+1u` HHKB 스플릿 백스페이스 · 노플렉스컷 · Geon Designer PCB 마운트 스테빌라이저 · JLCPCB 발주용)에 맞춰 생성·검증한 FR4 보강판 패키지입니다.

## 기존 `rule60-v3-hhkb-gas-plate-pcb-mount` 대비 개선점

기존 파일은 `7u` 스페이스바만 PCB 마운트용으로 넓혀져 있고 **좌시프트(`2.25u`)와 엔터(`2.25u`)는 순정 `13.50 mm` 그대로**였습니다. 이번 패키지에서는 **3개 스테빌 구역 전체를 PCB 마운트 전용으로 통일**했습니다.

| 구역 | Y 여유 범위 (스위치 중심 기준) | 양방향(북/남 철심) 호환 | 최소 외곽 벽 | 인접 스위치 최소 브릿지 | NPTH 최소 반경 여유 |
| --- | --- | --- | --- | --- | --- |
| **좌시프트 (`2.25u`)** | `-10.65 ~ +10.65 mm` | **대칭 양방향 호환** | `2.768 mm` | `1.400 mm` | `0.399 mm` |
| **엔터 (`2.25u`)** | `-10.65 ~ +10.65 mm` | **대칭 양방향 호환** | `5.281 mm` | `1.402 mm` | `0.399 mm` |
| **스페이스바 (`7.00u`)** | `-8.91 ~ +10.65 mm` | INKC 6095 북향 철심 기준 | `1.191 mm` | `1.402 mm` | `0.399 mm` |

- 외곽선: `plate_gas` (`285.90 × 105.45 mm`, 6개 가스켓 탭) 완전 동일
- 스위치 60개: 모두 정확히 `14.00 mm` 남북 클립 엣지 유지
- 라우팅 가공성: `1.00 mm` 엔드밀 도달 불가 면적 `0.0052 mm²` (`< 0.01 mm²` 기준 통과)
- 동박 풀백: 모든 외곽·타공 모서리에서 `0.50 mm` 이상 후퇴 (JLCPCB 최소 `0.30 mm`), 양면 풀 솔더마스크(오픈 패드 없음)

## 파일 목록

- `maru60-hhkb-full-pcb-mount-plate-fr4-gerber.zip` — **JLCPCB 업로드용 거버 ZIP** (`GKO / GTL / GBL / GTS / GBS`)
- `maru60-hhkb-full-pcb-mount-plate.dxf` — PC / POM / 알루미늄 CNC·레이저 컷용 DXF
- `maru60-hhkb-full-pcb-mount-plate-fit-coupon-1p6mm.3mf` — **발주 전 5분 실물 확인용 X2D 테스트 쿠폰** (`82 × 77 × 1.6 mm`, 엔터 `2.25u` + 스페이스바 `7u` 좌측 스테빌 포함)
- `plate-report.json` — 자동 기하·라우팅·여유 검증 리포트

## JLCPCB 주문 옵션 (권장)

1. [JLCPCB](https://jlcpcb.com) → **Add gerber file** → `maru60-hhkb-full-pcb-mount-plate-fr4-gerber.zip` 업로드 (`285.9 × 105.5 mm`, 2 Layer 자동 인식)
2. **PCB Qty:** `5` (최소 수량)
3. **PCB Thickness:** **`1.6 mm`**
4. **PCB Color:** `Black` / `Matte Black` / `White` / `Blue` 등 취향 선택
5. **Surface Finish:** **`HASL(with lead)`** 또는 `LeadFree HASL` *(노출 패드 없음 → ENIG 불필요)*
6. **Remove Order Number:** `Yes` 또는 `Specify a location` *(선택)*

> 발주 전 Geon Designer PCB 스테빌이 도착하면 먼저 `maru60-hhkb-full-pcb-mount-plate-fit-coupon-1p6mm.3mf`를 X2D로 출력해 `6095-trimode` 기판 + 스테빌 간섭이 0인지 확인한 뒤 결제하시는 것을 권장합니다.

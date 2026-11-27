# Maru60 상판 후면 조인트 실험 및 설계 기록 (`v7.17` ~ `v7.19` & `v7.18 + 순접`)

- **작성일:** 2026-11-27
- **대상 하우징:** Maru60 HHKB 60% 분할 상판 (`298.5 × 197.8 × 20.1 mm`, Bambu Lab X2D `256 × 256 mm` 베드, `6095-trimode` PCB, LUBAN 32 mm 볼캐치, CANOT M2 OD3.5×L3 인서트)
- **현재 공식 채택(실증 1티어):** **`v7.18` + 순접(CA, 시아노아크릴레이트)**
  - 공식 빌드 파일(`build_topcase_draft.py`, `verify_topcase.py`)은 `v7.18` 그대로 유지.
  - `v7.19` 무접착 대안 설계(`Kama-Bolt 직각 스텝 CSK`, `Gooseneck`)와 전체 FEA 스크립트·결과는 향후 무접착/분해형 리비전 필요 시 바로 꺼내 쓸 수 있도록 `tools/rear_joint_v719/`에 함께 보존함.

---

## 1. 최종 결론 및 실증 평가

1. **실물 검증 소감 (`v7.18 + 순접`):**
   - 이전 버전(`v7.17`) 대비 **비교 불가할 정도로 깔끔한 결합감과 제품 완성도** 확인.
   - 상단 외관(`Z=0`)이 단순 직선 분할로 가장 단정하며, 추가 볼트·인서트 없이 순접 도포만으로 백화 없이 깔끔하게 일체화됨.
2. **FEA 물리 검증 결과:**
   - **무접착 상태의 `v7.18`**은 볼캐치 탈착(`+Fz = 30 N`) 시 후면 접합부가 `16.15 mm` 들리며 분리되는 치명적 약점이 있었음.
   - **순접(CA)을 도포한 `v7.18`**은 후면 접착 면적 `243.3 mm²` + 전면 팜레스트 접착 면적 `1,905.0 mm²`가 작동하면서, 볼캐치 탈착 변위가 **`16.15 mm → 0.040 mm`**(400배 개선, 접착층 안전율 `9.94×`)로 급감하고 `90 N`(약 `9.2 kgf`) 극한 탈착에서도 박리 `0/158`로 버팀.
   - **유일한 주의 구간:** 상판만 단독으로 양손 비틀림(`+Mx = 1.5 N·m`)을 걸 때 후면 접착층에 박리 응력(`4.94 MPa`, 정상 순접 `SF 1.62×`, 약접착 시 `71/158` 부분 박리)이 집중됨. 하판 분리 시 한쪽 모서리만 꺾지 않고 양옆을 나란히 들어 올리면 실사용 문제 없음.

### 종합 티어표 (전체 상판 결합 · 실사용 기준)

| 티어 | 조합 | 강점 | 한계 / 트레이드오프 |
|---|---|---|---|
| **S** | **v7.19 Kama-Bolt + 순접** | 2점 볼트 클램핑 + 접착 이중 안전망 (강비틀림·낙하까지 무적) | 추가 인서트/나사 필요, 상단 직각 스텝 라인 |
| **A+** | **v7.19 Kama-Bolt 직각 스텝 (무접착)** | 순접·노화 걱정 제로, 분해/조립 가능, 비틀림(`SF 3.38×`)·탈착(`SF 11.6×`) 탄탄 | CANOT 인서트 1개 + `M2×6` 접시머리 1개 추가 |
| **A** *(실증 1티어)* | **v7.18 + 순접 (현재 출력본)** | **상단 외관 최상**, 추가 부품 0개, 인장(`0.002 mm`)·탈착(`0.040 mm` / `90 N` 생존) S티어급 | 상판 단독 강비틀림(`1.5 N·m`, `CA SF 1.62×`)·낙하 충격 시 취성 박리 주의, 재분해 불가 |
| **B** | **v7.19 Gooseneck (무접착)** | 순접·추가 볼트 없이 모든 하중 생존 (`SF 3.9~21×`) | 볼트/순접 대비 틈새 유격·강성 소폭 열세, 상단 해머헤드 라인 |
| **C** | **v7.17 (이전 버전, 무접착)** | 팜레스트 공유로 인장은 버팀 | 후면 접합부 구조·외관·정밀도 열세 |
| **D** | **v7.18 (무접착)** | 외관만 깔끔 | 볼캐치 탈착 시 `16.15 mm` 들림 (무접착 실사용 불가) |

---

## 2. 세대별 후면 조인트 설계 스펙 비교

| 항목 | `v7.17` (이전) | `v7.18` (현재 채택) | `v7.19 Gooseneck` (보존) | `v7.19 Kama-Bolt 직각 CSK` (보존) |
|---|---|---|---|---|
| **구조 원리** | 단순 BL 분할 | 45° X-스카프 + Y-랩 (`21 mm`) | 10° 역경사 해머헤드 텅 + 45° X-스카프 + BL 블라인드 스텁 | 직각 90° 볼트 블록 + 로마 X-아치 + 25 mm 2점 볼트 커플 |
| **추가 하드웨어** | 없음 | **없음 (+ 순접 CA 권장)** | 없음 | CANOT M2×3 인서트 1개 + `M2×6` 90° 접시머리(CSK) 1개 |
| **외벽 스커트 (`2.85 mm`)** | 분할 약화 | 연속 | `20.1 mm` 연속 (`0.000 mm³` 손실) | `24.1 mm` 연속 (`0.000 mm³` 손실) |
| **상단 외관 (`Z=0`)** | 단순 분할 | **직선 분할 (가장 깔끔)** | 10° 해머헤드 T자 라인 (`0.10 mm`) | 직각 90° 아키텍처 스텝 (`R0.40`, `0.06 mm`, 둥근 머리/사선 제거) |
| **무서포트 출력성** | 통과 | 통과 | `0.00 mm` 오버행 / `0.00 mm` 공중 홀 아크 | `1.5~1.8 mm` 직선 브리지 / `0.00 mm` 공중 홀 아크 |
| **50 mm 테스트 쿠폰** | — | — | `~5.1 g` (`maru60-v719-gooseneck-coupon-plate.3mf`) | `~5.0 g` (`maru60-v719-kama-bolt-csk-coupon-plate.3mf`) |

---

## 3. FEA 시뮬레이션 조건 및 결과

### 공통 물성 및 솔버 설정
- **재료 (PLA Matte 직교이방성):** `Exy = 2,600 MPa`, `Ez = 2,000 MPa`, `Gxy = 950 MPa`, `Gxz = Gyz = 780 MPa`, `ν = 0.35`
  - 허용 강도: **XY 면내 `32 MPa`** / **Z 층간 박리 `16 MPa`**
- **LUBAN 32 mm 스트라이크 플레이트:** 304 스테인리스 (`E = 193 GPa`, `18.0 × 7.2 × 2.0 mm`, `Ø3.20` 홀, `M2` 볼트 체결)
- **접촉 모델:**
  - 무접착 FEA: 순수 마찰 0 (`μ = 0`) 일방 압축 접촉 (가짜 접선 접착 스프링 완전 배제)
  - `v7.18 + 순접` FEA: 시아노아크릴레이트 응집층 (`E_CA = 2,000 MPa`, `G_CA = 800 MPa`, `t = 0.12 mm`, 요소별 실제 접촉 면적 기반) + 반복 취성 박리 판정 (`FI = sqrt((σ_n/σ_peel)² + (τ_t/τ_shear)²) > 1.0` 시 즉시 영구 박리 → 무마찰 접촉 전환)

---

### 실험 1: 50 mm 단독 쿠폰 4종 무접착 FEA (`1.0 mm` Hex8)

원시 데이터: [`fea_coupon_4way_unglued.json`](../tools/rear_joint_v719/results/fea_coupon_4way_unglued.json)

| 하중 조건 | `v7.17` 무접착 | `v7.18` 무접착 | `Gooseneck` 무접착 | `Kama-Bolt` 무접착 |
|---|---|---|---|---|
| **좌우 인장 (`-Fx = 30 N`)** | `0.105 mm` · SF `12.5×` | `0.292 mm` · SF `5.73×` | `0.125 mm` · SF `9.95×` | **`0.029 mm` · SF `18.7×`** |
| **비틀림 CW (`+Mx = 0.5 N·m`)** | `0.999 mm` · SF `2.56×` | `1.624 mm` · SF `2.38×` | `1.428 mm` · SF `2.57×` | **`0.572 mm` · SF `3.27×`** |
| **비틀림 CCW (`-Mx = 0.5 N·m`)** | `1.030 mm` · SF `2.54×` | `1.372 mm` · SF `2.56×` | `0.982 mm` · SF `3.57×` | **`0.571 mm` · SF `4.23×`** |
| **수평 굽힘 (`+Fy = 20 N`)** | `0.355 mm` · SF `5.54×` | `0.436 mm` · SF `6.17×` | `0.387 mm` · SF `4.96×` | **`0.208 mm` · SF `6.64×`** |
| **상하 누름 (`-Fz = 20 N`)** | `0.568 mm` · SF `4.18×` | `0.278 mm` · SF `8.05×` | `0.271 mm` · SF `7.70×` | **`0.123 mm` · SF `7.60×`** |
| **볼캐치 탈착 (`+Fz = 20 N`)** | `0.238 mm` · SF `6.65×` | **`4.881 mm` (들림)** | `0.435 mm` · SF `6.32×` | **`0.099 mm` · SF `9.41×`** |

---

### 실험 2: 전체 상판 결합 무접착 FEA (`298.5 × 197.8 × 20.1 mm`, 80 mm 팜레스트 + 전면 도브테일 3개 포함)

원시 데이터: [`fea_full_topcase_4way_unglued.json`](../tools/rear_joint_v719/results/fea_full_topcase_4way_unglued.json)

| 하중 조건 | `v7.17` 무접착 | `v7.18` 무접착 | `Gooseneck` 무접착 | `Kama-Bolt` (구 둥근형) | `Kama-Bolt` (**직각 스텝**) |
|---|---|---|---|---|---|
| **① 전체 인장 (`-Fx = 50 N`)** | `0.015 mm` · SF `19.4×` | `0.187 mm` · SF `8.50×` | `0.015 mm` · SF `21.2×` | `0.010 mm` · SF `22.5×` | **`0.013 mm` (dZ `0.000`) · SF `20.5×`** |
| **② 전체 비틀림 (`+Mx = 1.5 N·m`)** | `0.044 mm` · SF `3.79×` | `1.461 mm` · SF `2.80×` | `0.203 mm` · SF `3.94×` | `0.099 mm` · SF `3.30×` | **`0.140 mm` · VM `9.47 MPa` · SF `3.38×`** |
| **③ 후면 수평 굽힘 (`+Fy = 30 N`)** | `0.029 mm` · SF `6.69×` | `0.126 mm` · SF `7.60×` | `0.094 mm` · SF `5.49×` | `0.063 mm` · SF `6.86×` | **`0.081 mm` · SF `5.83×`** |
| **④ 볼캐치 탈착 (`+Fz = 30 N`)** | `0.034 mm` · SF `9.30×` | **`16.152 mm` · SF `1.87×` (실패)** | `0.258 mm` · SF `5.96×` | `0.059 mm` · SF `9.94×` | **`0.065 mm` · VM `2.75 MPa` · SF `11.6×`** |

> **인사이트:** 80 mm 팜레스트가 결합되면 전체 인장은 전 세대에서 대폭 개선되지만, 무접착 `v7.18`은 후면 볼캐치 탈착(`+Fz = 30 N`)에서 여전히 `16.15 mm` 벌어짐. 또한 `Kama-Bolt`를 둥근형에서 **직각 아키텍처 스텝**으로 다듬은 뒤에도 비틀림(`SF 3.30 → 3.38×`)과 볼캐치 탈착(`SF 9.94 → 11.63×`) 안전율이 오히려 개선됨.

---

### 실험 3: `v7.18 + 순접(CA)` 응집층·취성 박리 전체 상판 FEA

원시 데이터: [`fea_v718_ca_glued.json`](../tools/rear_joint_v719/results/fea_v718_ca_glued.json)  
접착 면적: **후면 `243.3 mm²` (`158` 노드쌍)** · **전면 팜레스트 `1,905.0 mm²` (`358` 노드쌍)**

| 하중 조건 | `v7.18` 무접착 | **`v7.18 + 순접` (정상 `8/10 MPa`)** | `v7.18 + 순접` (약접착 `4/5 MPa`) |
|---|---|---|---|
| **① 전체 인장 (`-Fx = 50 N`)** | `0.187 mm` · SF `8.50×` | **`0.002 mm` · PLA `61.4×` · CA `16.2×` (박리 0/158)** | `0.002 mm` · CA `8.10×` (박리 0/158) |
| **② 전체 비틀림 (`+Mx = 1.5 N·m`)** | `1.461 mm` · SF `2.80×` | `0.159 mm` · PLA `5.55×` · **CA `1.62×` (박리 `4.94 MPa`, 0/158)** | `0.206 mm` · **후면 박리 `71/158` (45%)** |
| **③ 후면 수평 굽힘 (`+Fy = 30 N`)** | `0.126 mm` · SF `7.60×` | **`0.072 mm` · PLA `7.38×` · CA `9.38×` (박리 0/158)** | `0.072 mm` · CA `4.69×` (박리 0/158) |
| **④ 볼캐치 탈착 (`+Fz = 30 N`)** | `16.152 mm` (실패) | **`0.040 mm` · PLA `13.8×` · CA `9.94×` (박리 0/158)** | `0.040 mm` · CA `4.97×` (박리 0/158) |
| **⑤ 극한 탈착 (`+Fz = 90 N ≈ 9.2 kgf`)** | 완전 분리 | **`0.119 mm` · PLA `4.58×` · CA `3.31×` (박리 0/158)** | `0.129 mm` · CA `1.72×` (박리 `1/158`) |

![v7.18 + 순접 전체 상판 4종 응력 분포](../tools/rear_joint_v719/results/renders/fea_full_v718_glued_4cases.png)

---

## 4. 보존된 `v7.19` 실험 설계 (`Kama-Bolt 직각 스텝` & `Gooseneck`)

두 후보 모두 2차 Council 하드닝 검증([`verification_summary.json`](../tools/rear_joint_v719/results/verification_summary.json))에서 **`ALL_PASSED`** (watertight, 단일 셸, 0 degenerate face, 91단계 수직 슬라이드 간섭 `0.000 mm³`, 기존 하판/보강판/12개 실리콘 개스킷 캡 간섭 `0.000 mm³`, `0.10`/`0.20 mm` 오프플레인 출력성 및 `0.00 mm` 공중 홀 아크) 통과.

### `Kama-Bolt` 직각 아키텍처 스텝 (`M2×6` 90° 접시머리 CSK)
- **핵심 치수 (`tools/rear_joint_v719/joints.py`):**
  - 외벽 분할선: `X = 29.00 mm` (`RightHalf` `2.85 mm` 연속 스커트 `24.10 mm`)
  - 직각 볼트 블록: `X = 24.65..31.95` (`7.30 mm`), `Y = 188.60..195.80` (`7.20 mm`), 코너 `R0.40`, `Z = 0..5.00`
  - 체결 볼트: `(28.30, 191.75)` — RightHalf CANOT 보어 `Ø3.20` (`Z = 1.80..5.00`), LeftHalf `45°` 로마 X-아치 (`Z = 5.00..7.25`, 최종 브리지 `1.92 mm`) + `0.20 mm` 희생 멤브레인 (`Z = 7.25..7.45`) + `90°` 원뿔 CSK 좌면 (`Z = 7.60..8.65`, `Ø2.20 → Ø4.30`)
  - `M2×6` CSK 체결 마진: 황동 맞물림 **`2.50 mm`**, 보어 바닥 여유 **`0.70 mm`**, 머리 매립 **`1.19 mm`**, 카운터보어↔내벽 **`1.02 mm`** (`M2×5` CSK도 `1.50 mm` 체결 가능)

| X2D 쿠폰 배치 (`~5.0 g`) | 수직 결합 분해도 | 조립도 (하부 2점 볼트) | 상단 외관 (직각 스텝) |
|---|---|---|---|
| ![plate](../tools/rear_joint_v719/results/renders/kama_bolt_rect_plate.png) | ![exploded](../tools/rear_joint_v719/results/renders/kama_bolt_rect_exploded.png) | ![assembled](../tools/rear_joint_v719/results/renders/kama_bolt_rect_assembled.png) | ![top](../tools/rear_joint_v719/results/renders/kama_bolt_rect_top.png) |

### `Gooseneck` (순수 2피스 · 무부품 해머헤드)
- **핵심 치수:** `10°` 역경사 해머헤드 텅(`X = 25.50..33.00`), 유클리드 균일 `0.10 mm` 오프셋 소켓, `R0.80` 루트 필렛, `1.00 mm` 최소 스카프 캡 + `45°` X-스카프(`0.00 mm` 평면 오버행), `1.80 mm` 무절단 상판 아래 블라인드 BL 스텁 테논.

| X2D 쿠폰 배치 (`~5.1 g`) | 수직 결합 분해도 | 조립도 | 상단 외관 |
|---|---|---|---|
| ![plate](../tools/rear_joint_v719/results/renders/gooseneck_plate.png) | ![exploded](../tools/rear_joint_v719/results/renders/gooseneck_exploded.png) | ![assembled](../tools/rear_joint_v719/results/renders/gooseneck_assembled.png) | ![top](../tools/rear_joint_v719/results/renders/gooseneck_top.png) |

---

## 5. 아카이브 파일 목록 및 재현 방법

- **설계 & 검증 코드:**
  - [`tools/rear_joint_v719/joints.py`](../tools/rear_joint_v719/joints.py) — `Kama-Bolt` 직각 CSK & `Gooseneck` 전체 상판 빌더
  - [`tools/rear_joint_v719/verify_v719.py`](../tools/rear_joint_v719/verify_v719.py) — 하드닝 전체 상판 검증 스위트
  - [`tools/rear_joint_v719/build_and_verify.py`](../tools/rear_joint_v719/build_and_verify.py) — 두 후보 전체 상판 3MF 빌드 & 검증
  - [`tools/rear_joint_v719/build_kama_bolt_coupon.py`](../tools/rear_joint_v719/build_kama_bolt_coupon.py), [`tools/rear_joint_v719/build_gooseneck_coupon.py`](../tools/rear_joint_v719/build_gooseneck_coupon.py) — 50 mm 쿠폰 빌더
- **FEA 시뮬레이션 스크립트:**
  - [`tools/rear_joint_v719/fea/fea_sim.py`](../tools/rear_joint_v719/fea/fea_sim.py) — 3D 직교이방성 Hex8 + 일방 접촉 코어
  - [`tools/rear_joint_v719/fea/run_all_4way_honest.py`](../tools/rear_joint_v719/fea/run_all_4way_honest.py) — 50 mm 쿠폰 4종 무접착 FEA
  - [`tools/rear_joint_v719/fea/fea_full_topcase.py`](../tools/rear_joint_v719/fea/fea_full_topcase.py) — 전체 상판 4종 무접착 FEA
  - [`tools/rear_joint_v719/fea/run_v718_glued_fea.py`](../tools/rear_joint_v719/fea/run_v718_glued_fea.py) — `v7.18 + 순접(CA)` 응집층·박리 FEA
- **보존 결과물 (`tools/rear_joint_v719/results/`):**
  - 검증·FEA JSON 4종 (`verification_summary.json`, `fea_coupon_4way_unglued.json`, `fea_full_topcase_4way_unglued.json`, `fea_v718_ca_glued.json`)
  - 50 mm 쿠폰 3MF 2종 (`coupons/maru60-v719-kama-bolt-csk-coupon-plate.3mf`, `coupons/maru60-v719-gooseneck-coupon-plate.3mf`)
  - 렌더링 & FEA 응력 분포 PNG 13종 (`renders/`)

```bash
# v7.19 전체 상판 후보 빌드 + 하드닝 검증
.venv/bin/python tools/rear_joint_v719/build_and_verify.py

# v7.19 50 mm 쿠폰 재생성
.venv/bin/python tools/rear_joint_v719/build_kama_bolt_coupon.py
.venv/bin/python tools/rear_joint_v719/build_gooseneck_coupon.py

# 전체 상판 무접착 FEA & v7.18 + 순접(CA) FEA 재현
.venv/bin/python tools/rear_joint_v719/fea/fea_full_topcase.py
.venv/bin/python tools/rear_joint_v719/fea/run_v718_glued_fea.py
```

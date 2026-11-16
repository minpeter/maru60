# 정품 볼캐치 하판 나사 중앙 정렬 — 2026-11-15

사용자가 정품 볼캐치의 장착 나사는 중앙에 있다고 확인하고 수정을 요청했다.
상판 포켓의 둥근 확장부 중심을 하판 나사 중심으로 사용한 기존 추정을 폐기했다.
네 곳의 나사 8개를 모두 안쪽으로 1.575 mm 옮겨 볼캐치·상판 걸쇠 중심선에 맞춘다.
나사 간격 25.50 mm는 기존 사진 추정값이며 이번 확인으로 실측값이 되지는 않는다.

6095 tri-mode / 정품 Rule 60 V3 볼캐치 / CANOT M2 OD3.5 L3 / 배터리 홈 없는 하판.
가스켓 홈 전체 높이 4.80 mm, 볼캐치 받침 깊이 5.61 mm, 상판 v7.16 형상 유지.

| 위치 | 중심 → 바깥면 | Ø3.2 구멍 끝 → 바깥면 | OD3.5 인서트 끝 → 바깥면 |
| --- | ---: | ---: | ---: |
| BL | 4.000 mm | 2.400 mm | 2.250 mm |
| BR | 4.150 mm | 2.550 mm | 2.400 mm |
| FL | 4.110 mm | 2.510 mm | 2.360 mm |
| FR | 4.110 mm | 2.510 mm | 2.360 mm |

거리는 받침면 Zp15.30에서 직선 바깥면까지의 CAD 평면 치수다.

## 파일

- [수정 하판 좌우 + 선택적 핏 쿠폰 ZIP](maru60-bottom-centered-6095-stock-inserts.zip)
- [하판 왼쪽](print/maru60-bottom-centered-6095-stock-inserts-left.3mf),
  [하판 오른쪽](print/maru60-bottom-centered-6095-stock-inserts-right.3mf)
- [수정 전후 화면](view.html), [기하·좌표 출처](geometry.json),
  [GPU 렌더 기록](render-receipt.json)
- `before/`: 수정 직전 검증된 상·하판과 소스. `after/`: 수정 후 검증된 파일과 소스.
- [형상 비교](change-audit.json), [출력 파일 해시](print/manifest.json)
- [X2D PETG 출력 설정·슬라이싱 결과](slicing/README.md): 슬라이서 검증 완료,
  좌우 로컬 전송·다운로드 해시 검증 완료. 사용자가 출력을 보류함(2026-11-15).
  왼쪽 USB 서포트 접촉면은 PLA Matte.

현재 후속 작업은 [LUBAN 32 mm 호환 볼캐치 쿠폰](../luban32-fit-coupon-20261115/README.md)이다.
정품 하판과 쿠폰 모두 새 출력은 시작하지 않았으며, 출력 전 사용자 검수 조건을 유지한다.

수정 전 메시와 현재 검증된 메시를 비교해 나사 구멍 이외의 차이가 0 mm³,
상판 좌우 차이도 각각 0 mm³임을 확인했다. 기존 제작 2차 보관 파일의 해시도 유지했다.
실물 제작 회차를 새로 부여하지 않았으며, 이번 수정의 실물 조립·강도 확인은 아직 없다.

## 검증과 재현

상·하판 검증 `ALL_PASSED`:

```sh
uv run python -m maru60.pipeline --board 6095-trimode --catches stock --inserts --no-battery-bay
uv run python rendering/bottom-catch-centered-20261115/audit.py
uv run python rendering/bottom-catch-centered-20261115/prepare.py
```

회귀 테스트 10개 통과: [중앙 정렬 2개](alignment-tests.log),
[인서트 3개](insert-tests.log), [LUBAN 3개](luban-tests.log),
[조합 파이프라인 2개](workflow-tests.log).
새 검증은 생성기의 나사 좌표 함수를 재사용하지 않고 상판 걸쇠 중심선에서 예상 좌표를
계산해 실제 STL의 구멍을 검사한다. 수정 전 메시를 같은 검사에 넣으면 8곳 각각
16.247 mm³가 막혀 실패하고 수정 후에는 모두 0 mm³다. 포켓 외형 파라미터를
바꿔도 나사 위치가 움직이지 않는 회귀 검사도 포함한다.

`render.py`는 `ssh llm-labs`의 RX 570, Blender Cycles HIP로 실행한다.
CPU 장치 비활성화, 128 samples. 수정 전과 동일한 카메라로 전체·수직·경사 렌더를
생성하고, `annotate.py`가 저장된 카메라 투영값으로 중심선을 표시한다.
금색 인서트는 OD3.5 L3 기준 외형으로 나사산·너링과 열삽입 변형을 생략한다.

조립 시 휨·뜸의 단일 원인이나 완전 해결을 입증하는 시험은 아니다. 기존 사진 두 조합은
기판·보강판·가스켓이 모두 장착된 상태였으며, 실제 하판 리비전도 확정되지 않았다.

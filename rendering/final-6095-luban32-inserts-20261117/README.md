# 최종 상·하판 — 6095 / LUBAN 32 mm / CANOT 인서트

2026-11-17 사용자가 수정 쿠폰의 정상 결합을 보고하고, 호환 볼캐치와 인서트가
있는 전체 상·하판의 최종 렌더·커밋·원격 main 반영을 요청했다.

- [조립 상태](assembled.png), [상판 내부](top-interior.png), [하판 내부](bottom-interior.png).
- [보기 전환](view.html), [Blender 장면](final-6095-luban32-inserts.blend), [렌더 기록](render-receipt.json).
- [최종 출력 파일 4개와 ZIP](../../models/final-6095-luban32-inserts-20261117/README.md).
- [상판 CAD 검증](geometry/topcase/verification.json), [하판 CAD 검증](geometry/bottomcase/verification.json),
  [회귀 검사 14개](regression.log), [패키지·쿠폰 형상 대조](package-verification.json).

## 준비 상태

6095 tri-mode / `luban32` / 상·하판 CANOT 인서트 / 배터리 홈 없음 조합을
현재 소스에서 다시 생성했다. 네 상판 포켓의 안쪽 턱 제거, 받침면 간격 11 mm,
가스켓 홈 높이 4.80 mm와 v7.16 상판 짜맞춤 끝벽 수정이 포함된다.
상판 8개·하판 8개 인서트 자리와 공구 접근, 상·하판 맞물림, 기판·보강판·가스켓
CAD 간섭, 메시 폐합 및 출력 방향 검사가 통과했다.

최종 전체 형상에서 FR 쿠폰 영역을 잘라 실제 시험한 쿠폰과 비교했다. 체적 차이는
상판 0.00000538 mm³ / 하판 0.00002903 mm³로 메시 수치 정밀도 범위다.
각 출력 3MF는 검증 산출물을 그대로 복사했으며 SHA256으로 연결된다.

사용자가 보고한 약 **0.4 mm 틈은 금속 볼캐치 부품 사이에만** 있다.
결합은 잘 된다는 관찰을 기록하고 형상 보정 없이 유지했다.
[실물 관찰 기록](../../evidence/assembly/luban32-coupon-fit-20261117.json).
전체 하우징 조립·휨·장기 유지력까지 검증했다는 의미는 아니다.

출력 형상 준비와 [전체 4개 검토용 슬라이싱](slicing-review-20261117/README.md)을 완료했다.
상판 PLA / 하판 PETG, 벽 4줄 / 인필 20%이며, 하판 돌출 턱과 왼쪽 USB 브리지에
서포트를 지정했다. 전체 출력은 아직 시작하지 않았다. 인서트 열삽입·나사 체결과
전체 실물 조립 검증은 남아 있다.
이 묶음에 새 실물 제작 회차 번호를 부여하지 않았다.

## 렌더

검증된 전체 메시를 그대로 사용하고 표시용 회전·평행이동만 적용했다.
파랑/주황은 내보낸 좌우 부품을 구분하는 색상이다. 금색은 CANOT OD3.5 × L3의
명목상 설치 위치를 보여주는 슬리브이며 나사산·너링·열삽입 변형은 생략했다.
볼캐치 금속 본체, 기판, 보강판, 가스켓은 그리지 않았으므로 빈 하우징의 내부가 보인다.

```sh
uv run python -m maru60.pipeline --board 6095-trimode --catches luban32 --inserts --no-battery-bay
uv run python -m unittest tests.test_luban_catches tests.test_strike_inserts tests.test_stock_catch_alignment tests.test_housing_workflow tests.test_export_provenance
uv run python rendering/final-6095-luban32-inserts-20261117/prepare.py
blender --background --factory-startup --threads 12 --python rendering/final-6095-luban32-inserts-20261117/render.py
```

`geometry/`는 이번 검증 입력과 결과의 보관본이다. 새 설계 변경을 반영할 때는
빌드와 검증을 다시 하고 보관본을 갱신해야 한다. `prepare.py`는 검증 해시가
현재 소스와 다르면 패키징을 거부한다.

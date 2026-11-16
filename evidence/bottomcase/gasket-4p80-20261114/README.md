# 가스켓 홈 높이 4.80 mm — 2026-11-14

사용자 요청으로 하판의 앞뒤 가스켓 홈 6곳을 0.36 mm 더 깊게 수정했다.
상판 홈 3.39 mm와 하판 홈 1.41 mm가 합쳐져, 결합 시 받침면 사이가 4.80 mm가 된다.
상판 받침면은 Zp 6.30, 결합면은 Zp 9.69, 하판 받침면은 Zp 11.10 mm다.

6095 tri-mode, 정품 볼캐치, CANOT 인서트, 배터리 홈 없는 하판으로 검증했다.
새 실물 제작 회차와 출력 결과는 아직 없다. 실물 제작 2차 상판 파일은 그대로다.

- [형상 비교](change-audit.json): 기존 main 대비 추가된 재료 없음. 6개 홈과
  USB 옆의 기존 홈 입구에서 Zp 10.74–11.10 mm 구간만 제거됨. 상판은 보관된
  v7.15 출력 형상과 차이 0 mm³.
- [조립·출력 검증](verification.json): `ALL_PASSED`. 가스켓 12개의 벽 간섭과
  받침면 접촉, 케이스 결합, 볼캐치·인서트, 기판·USB, 짜맞춤과 출력 가능성 확인.
- 기존 `tests.test_strike_inserts`, `tests.test_luban_catches`: 6개 테스트 통과.

상하 가스켓 두께가 같다고 놓은 기하학적 기준에서 보강판 상면은 Zp 7.95 mm,
각 가스켓 플랜지는 1.65 mm다. 이 위치에서 기판·USB 간섭은 없으며, USB 몸체와
기본 바닥 높이 사이 계산 간격은 0.39 mm다. 이는 실측 안착 위치나 실리콘 탄성
해석 결과가 아니며, 기존 Zp 7.50 기준 이동 게이지 검사도 함께 유지했다.

현재 생성된 출력 파일:

- [왼쪽 하판 3MF](../../../build/6095-trimode/canot-inserts/no-battery-bay/bottomcase/maru60-hhkb-bottomcase-left.3mf)
- [오른쪽 하판 3MF](../../../build/6095-trimode/canot-inserts/no-battery-bay/bottomcase/maru60-hhkb-bottomcase-right.3mf)
- [핏 확인용 쿠폰 3MF](../../../build/6095-trimode/canot-inserts/no-battery-bay/bottomcase/maru60-hhkb-bottomcase-fit-coupon.3mf)

`build/`는 로컬 생성 폴더다. 기존 `models/`의 배포 파일은 이번 작업에서 갱신하지
않았으며, 변경 내역은 [제작 기록](../../../docs/print-history.md)에 이어서 기록했다.

재현 명령:

```sh
uv run python -m maru60.pipeline --board 6095-trimode --catches stock --inserts --no-battery-bay
uv run python evidence/bottomcase/gasket-4p80-20261114/audit.py
uv run python -m unittest tests.test_strike_inserts tests.test_luban_catches
```

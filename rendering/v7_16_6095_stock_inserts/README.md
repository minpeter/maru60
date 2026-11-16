# v7.16 — 파란 반쪽으로 마감하는 상단 짜맞춤

2026-11-14, 사용자가 2차 출력의 맨 위 주황색 짜맞춤 끝벽이 얇고 잘 휜다고
보고해 수정했다. 최소 0.90 mm이던 끝벽을 파란색 `LeftHalf`로 넘기고,
`FrontBezelWallJoint`가 안쪽 벽 Y=82.80까지 이어지게 했다. 주황색 소켓의
키보드 쪽 끝을 열고 손목받침 쪽 압축 리브와 기존 출력 경사·접착 간극을 유지했다.

- [수정 후 전체 렌더](maru60-v7.16-two-tone.png), [중앙 확대](two-tone-detail.png),
  [수정 전후 보기](view.html). llm-labs RX 570 / Cycles HIP 사용.
- [형상 비교](change-audit.json): 아래 두 짜맞춤, 상판 표면, 기판 접합부 보존.
  기존 주황색 끝벽의 검사 영역이 파란 반쪽에만 포함됨.
- [상판 검증](geometry/verification.json), [하판 검증](bottom-verification.json):
  `ALL_PASSED`. 6095 / 정품 볼캐치 / CANOT 인서트 / 하판 배터리 홈 없음.
  하판의 가스켓 홈 높이 4.80 mm 수정도 유지됨.
- [회귀 테스트](regression.log): 8개 통과. [GPU 렌더 기록](render-receipt.json).

좌우 모두 새 형상으로 사용한다. 새 파란 반쪽은 이전 주황색 끝벽과 겹친다.
이번 형상은 아직 실물 출력·강성 시험 전이며, 제작 2차 보관 파일은 수정하지 않았다.
새 생성 파일은 [왼쪽](geometry/maru60-hhkb-left-plate.3mf),
[오른쪽](geometry/maru60-hhkb-right-plate.3mf),
[핏 확인용 쿠폰](geometry/maru60-fit-test-coupons.3mf)에 보관했다.

검증된 파일을 `geometry/`에 보관한 뒤 로컬에서
`uv run python rendering/v7_16_6095_stock_inserts/prepare.py`와 `audit.py`를 실행한다.
원격 Blender는 이 폴더의 `render.py`, `shell-meshes.json`, `insert-sites.json`을
사용한다. 이전 v7.15와 같은 카메라·조명을 유지했다.

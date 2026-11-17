# 호환 볼캐치 상판 — 안쪽 턱 제거

2026-11-16 사용자가 흰색 PLA 쿠폰의 안쪽 턱에서 금속이 걸린다고 확인했다.
받침면 Zp=5.00 mm 앞에 남은 Zp=6.30 mm 턱을 제거해 포켓이 내부 개구부로
이어지도록 수정했다. `--catches luban32`의 앞·뒤 네 상판 포켓에 적용된다.
쿠폰은 수정한 실제 상·하판의 FR 장착부를 다시 잘라 생성했다.

- [수정 상판 3MF](maru60-luban32-coupon-upper.3mf) / [STL](maru60-luban32-coupon-upper.stl)
- [상·하 한 쌍 3MF](maru60-luban32-coupon-pair.3mf)
- [수정 렌더](upper-no-inner-lip.png) / [전후 보기](view.html)

위 파일은 **형상 파일**이다. 2026-11-17 수정 상판만 파란색 PLA / 인필 5%로
[별도 슬라이싱·전송 후 출력 시작을 확인](slicing-blue-upper-infill5-20261117/README.md)했다.
기존 하판 쿠폰과 형상이 같으므로 수정 상판을 기존 하판과 대조할 수 있다.
금속 받침면 간격 11 mm, 상판 나사 피치 11 mm, 하판 피치 25 mm,
Ø3.2 × 3.2 mm 인서트 구멍은 유지된다. 2026-11-17 사용자는 수정 쿠폰이 잘 결합되고
약 0.4 mm 틈은 금속 볼캐치 부품 사이에만 있다고 보고했다.
[실물 관찰 기록](../../evidence/assembly/luban32-coupon-fit-20261117.json).

## 검증

- 관련 회귀 검사 9개 통과. 끼움 경로 검사는 수정 전 8개 조합
  (앞·뒤 네 장착부 × 셀프태핑/인서트)에서 실패했고 수정 후 통과했다.
- [전후 비교](change-verification.json): 정품 볼캐치 옵션의 형상 차이 0,
  호환 옵션은 네 포켓의 안쪽 개구부에서만 재료가 제거됨. 받침면 아래 변화 0.
  기존 출력 쿠폰 대비 상판 22.0796 mm³ 제거, 하판 차이 0.
- [쿠폰 CAD 검사](verification.json): 금속 삽입 경로의 턱 없음, 인서트 구멍·바닥·
  주변 재료·공구 접근, 상·하판 닫힘 경로, 메시 폐합·단일 연결·3MF 역변환 통과.
- 금속 폭 7.2 mm 가정은 그대로다. 단순 외곽을 8 mm로 넓힌 비교에서는
  다른 부위와의 겹침 26.0784 mm³가 남으므로 실제 금속 전체가 맞는다고 단정하지 않는다.

```sh
uv run python tools/build_luban_catch_coupon.py --board 6095-trimode --output rendering/luban32-no-inner-lip-20261116
uv run python -m unittest tests.test_luban_catches tests.test_strike_inserts tests.test_stock_catch_alignment
uv run python rendering/luban32-no-inner-lip-20261116/verify_change.py
blender --background --factory-startup --threads 12 --python rendering/luban32-no-inner-lip-20261116/render.py
uv run python rendering/luban32-no-inner-lip-20261116/build_section.py
```

원본 출력 파일은 `../luban32-fit-coupon-20261115`에 보존했다.
수정 상판 쿠폰 출력에 새 실물 제작 회차를 부여하지 않았다. 프린터의 정확한 완료 시각은
별도 조회하지 않았고, 이후 쿠폰 결합 결과는 사용자 보고로 기록했다.
[최종 전체 상·하판 파일과 렌더](../final-6095-luban32-inserts-20261117/README.md).

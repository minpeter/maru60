# 호환 볼캐치 쿠폰 — 인필 5% 재슬라이싱

2026-11-16. 사용자가 시험 후 부수기 편하도록 인필을 낮춰 재슬라이싱 요청.
같은 상·하부 쿠폰의 **gyroid 인필을 20% → 5%**로 변경했다.

[인필 5% G-code 3MF](maru60-luban32-coupon-petg-infill5.gcode.3mf)

- Bambu Lab X2D (N6), 0.4 mm Standard 노즐, Bambu PETG Translucent.
- 레이어 0.10 mm, 첫 층 0.20 mm, 벽 4줄, 상·하면 최소 두께 1 mm.
- 브림 3 mm, 서포트·재료 교체·프라임 타워 없음.
- 예상 **54분 55초 / 9.05 g**. AMS 3번 PETG 사용 예정이며 전송·배정하지 않았다.
- 인서트·볼캐치 장착부 치수, 부품 크기와 출력 방향을 유지했다.

작은 쿠폰에서 벽·고체 채움이 차지하는 비중이 커서 인필 감소로 쉽게 부서진다고
보장할 수 없다. 금속 안착과 잠금 시험에 필요한 벽을 유지한 설정이다.
실물 강도·인서트 회수 용이성은 아직 시험하지 않았다.

**프린터 전송·출력하지 않음. 출력 전 사용자 검수 조건을 유지함.**
기존 20% 파일은 이전 폴더와 ZIP에 그대로 보관했다.

## 검증

[검증 기록](slice-validation.json): Bambu Studio 2.8.2.61 종료 코드 0,
슬라이서 경고 메시지 없음. 이전 20% 작업과 프로젝트 설정의 차이는
`sparse_infill_density` 한 항목뿐이다. 두 부품 메시가 원본과 배치 이동 외
동일하며, 기종 N6·PETG 한 재료·베드 범위·G-code 내부 MD5를 확인했다.

CLI의 기존 썸네일 생성 실패가 반복됐다. 비정상 첫 층 시간 XML 메타데이터만
동일 작업 JSON의 `0`(정보 없음)으로 정리했다. G-code 바이트는 변경하지 않았다.
[보정 기록](metadata-repair.json). 로그의 제조사 종료 명령 진단은 이전과 같으며,
제조사 시작·종료 G-code는 유지했다.

```sh
python3 rendering/luban32-fit-coupon-20261115/slicing-infill5-20261116/reslice.py
python3 rendering/luban32-fit-coupon-20261115/slicing-infill5-20261116/validate_slice.py
```

[쿠폰 부품·조립 안내](../README.md). 전체 프레임 휨과 내부 부품 간섭은 이
국소 쿠폰의 검증 범위에 포함되지 않는다.

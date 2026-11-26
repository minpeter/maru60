# 전체 상·하판 슬라이싱 — 출력 전 검토용

2026-11-17, 최종 6095 / LUBAN32 / 상·하판 인서트 / 배터리 홈 없음 형상
4개를 각각 별도 플레이트로 슬라이싱했다. 상판은 PLA, 하판은 PETG다.
프린터 조회·전송·출력 시작은 하지 않았다. 색상과 AMS 슬롯은 아직 지정하지 않았다.

[검토 파일 4개 ZIP](maru60-full-case-review-slices.zip) · [검증 결과와 SHA256](validation.json)

| 부품 | 재료 | 예상 시간 | 사용량 | 레이어 | 파일 |
| --- | --- | --- | --- | --- | --- |
| 상판 왼쪽 | PLA | 4시간 19분 | 95.97 g | 126 | [G-code 3MF](top-left/maru60-top-left-pla-review.gcode.3mf) |
| 상판 오른쪽 | PLA | 3시간 55분 | 84.68 g | 126 | [G-code 3MF](top-right/maru60-top-right-pla-review.gcode.3mf) |
| 하판 왼쪽 | PETG | 4시간 58분 | 97.58 g | 132 | [G-code 3MF](bottom-left/maru60-bottom-left-petg-review.gcode.3mf) |
| 하판 오른쪽 | PETG | 3시간 45분 | 71.90 g | 112 | [G-code 3MF](bottom-right/maru60-bottom-right-petg-review.gcode.3mf) |

합계 약 **16시간 57분 / 350.12 g**. 시간은 슬라이서 추정치이며 부품 교체 시간은 제외한다.

## 검토 설정

- Bambu Studio 02.08.02.61, X2D / N6 / 0.4 mm Standard, Textured PEI Plate.
- 벽 4줄, gyroid 인필 20%, 상·하면 5층, 바깥쪽 브림 5 mm.
- 기본 레이어 0.20 mm. 상판 Z 4.8–10.0 mm는 0.10 mm로 세분화했다.
  받침면 5.0 mm와 가스켓 홈 6.3 mm가 실제 레이어 높이에 들어간다.
- 상판 서포트 없음. 하판은 바깥쪽 돌출 턱 아래를 수동 지정하고,
  왼쪽은 USB 브리지 아래도 지정했다. 본체와 같은 PETG로 서포트·접촉면을 출력한다.
  상단 Z 간격 0.20 mm / 접촉면 3층 / XY 간격 0.35 mm다.
- 기존 프로젝트 PLA Matte와 PETG Translucent 프로파일을 사용했다.
  PLA 노즐 220°C / 베드 55°C, PETG 첫 층 250°C 이후 245°C / 베드 70°C.
  프로파일 색상은 미리보기용이다. 실제 사용할 필라멘트에 맞는지 출력 전에 확인한다.

## 확인 범위와 남은 검토

`validate.py`로 네 원본의 SHA256, 메시와 출력 방향 보존, G-code MD5,
256 mm 베드 내 모델·브림·서포트 압출 경로, 단일 도구 사용, 실제 세분 레이어,
하판 서포트·접촉면 생성, 재료·인필·벽 설정을 확인했다.
네 슬라이서 프로세스의 종료 코드와 결과 코드는 0이고 최종 작업 경고 문자열은 비어 있다.

CLI 로그에는 ZFiller, 제조사 종료 G-code의 T 명령 파서 및 헤드리스 디스플레이
진단이 남아 있다. 네이티브 썸네일과 첫 층 시간은 생성되지 않았다.
첫 층 시간의 비정상 메타데이터는 네이티브 JSON의 0(사용 불가)으로 교정한 이력이
각 부품의 `metadata-repair.json`에 있으며 G-code 자체는 변경하지 않았다.
이 검사는 Bambu Studio GUI에서 모든 레이어를 시각 검토한 결과를 대신하지 않는다.

실제 인서트 열삽입·나사 체결 시험은 아직 남아 있다. 특히 하판 뒤쪽 인서트 아래
약 0.82 mm 바닥의 변형과 나사 끝 간섭을 먼저 확인할 것을 권한다.
PETG 서포트 제거성, 전체 하우징 휨, 네 볼캐치 동시 잠금 및 내부 부품을 넣은 조립도
실물 검증 전이다. 슬라이싱 완료를 전체 출력 승인이나 실물 적합 판정으로 취급하지 않는다.
[출력 전 상세 검토](../../../evidence/assembly/preprint-review-20261117/README.md).

## 재현과 기록

```sh
uv run python rendering/final-6095-luban32-inserts-20261117/slicing-review-20261117/slice_all.py
uv run python rendering/final-6095-luban32-inserts-20261117/slicing-review-20261117/validate.py
```

`profiles/`에 설정, 각 부품 폴더에 입력 3MF·슬라이서 명령·로그·결과·경로 검증을 보관한다.
ZIP에는 검토용 G-code 3MF 4개와 이 문서, 검증 결과, 설정 및 서포트 지정 기록을 담았다.
원본 형상 패키지는 [기존 최종 출력 형상](../../../models/final-6095-luban32-inserts-20261117/README.md)을 사용한다.

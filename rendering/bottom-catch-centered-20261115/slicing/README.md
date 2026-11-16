# 수정 하판 PETG 출력 준비 — 2026-11-15

**슬라이서 검증·좌우 파일 전송·다운로드 해시 검증 완료. 출력은 사용자 검수 대기.**
사용자가 출력 전에 반드시 검수받으라고 지정했으며, 시작 승인은 아직 받지 않았다.
출력 시작 명령은 보내지 않았다. 실물 제작 회차를 새로 지정하지 않았다.
프린터가 보고한 모델은 **Bambu Lab X2D / N6**, 양쪽 0.4 mm Standard 노즐이다.
이 파일은 X1 Carbon용 G-code가 아니다.

## 결과 파일

| 부품 | 출력 파일 | 예상 시간 | 재료 |
| --- | --- | --- | --- |
| 오른쪽 | [PETG G-code 3MF](maru60-bottom-centered-right-petg.gcode.3mf) | 약 3시간 36분 | PETG 68.62 g |
| 왼쪽 | [PETG + PLA 접촉면 G-code 3MF](maru60-bottom-centered-left-petg-pla.gcode.3mf) | 약 5시간 44분 | PETG 104.28 g + PLA 8.45 g |

오른쪽은 서포트 없이, 왼쪽은 CAD에서 확인한 USB 지붕의 아래쪽 64개 삼각형
(76.6154 mm²)에만 서포트를 지정했다. 원본 CAD 메시의 좌표·삼각형 연결은
출력 배치 평행이동을 제외하고 그대로다.

공통: 0.20 mm 레이어, 벽 4겹, 상·하단 5겹, gyroid 20%, 외벽 45 mm/s,
바깥 브림 5 mm, elephant foot 0.15 mm, 추가 XY/구멍 보정 0,
Textured PEI. PETG는 Bambu PETG Translucent 프로필(GFG01), 접촉면은
Bambu PLA Matte(GFA01) 프로필이다. PETG 노즐 첫 층 250°C / 이후 245°C,
베드 70°C, 최대 체적 유량 6 mm³/s. 전환 중 온도 제어는 제조사 프로필을 따른다.

왼쪽 서포트 몸통은 PETG, 상부 접촉면은 PLA 3겹, 상부 Z 간격과 접촉면 패턴 간격은 0.
하부 접촉면은 0겹, 하부 Z 간격 0.20 mm, 본체와 서포트 XY 간격 0.35 mm.
두 재료 모두 주 노즐에 수동 배정했고, 양방향 전환 flush volume을 800 mm³로 설정했다.
이는 이번 준비에서 선택한 값이며 이 재료·프린터 조합의 강도 시험으로 검증한 값은 아니다.
본체·인필·서포트로 잔여 재료를 흘려 넣는 옵션은 껐다. 프라임 타워는 켰다.
실제 생성된 G-code의 PLA 압출 이동은 접촉면·프라임 타워·전환 동작에만 있다.

AMS에서 확인한 배정은 **슬롯 3 PETG / 슬롯 2 흰색 PLA Matte**다.
출력 시 재료 배정을 확인해야 하며, G-code 파일만으로 현재 AMS 슬롯이 고정되는 것은 아니다.
오른쪽을 먼저 출력하고, 두 번째 부품은 베드를 다시 비웠다는 확인 후 시작한다.

## 근거와 검증 범위

[Prusa 공식 Combining materials (XL/+)](https://help.prusa3d.com/article/combining-materials-xl_498103)의
PLA + PETG 절에는 PETG 본체와 PLA 서포트, 반대 조합 모두 성공적으로 시험했다고 나온다.
그 문서의 장비는 별도 툴헤드 방식이다. 이 근거가 이번 **같은 노즐 AMS 교체 / PLA Matte**의
실물 접착·분리 품질이나 PETG 층간 강도를 검증해 주지는 않는다.
현재 등록된 보조 노즐 재료 GFS02 “Support for PLA”는 GFS05
“Support for PLA/PETG”와 다르므로 PETG용이라고 간주하지 않았다.

- Bambu Studio 02.08.02.61의 두 작업 모두 `return_code: 0`. 검사 생략 옵션 사용 안 함.
- [검증 기록](validation.json): N6 기종, 배치 범위 검사 결과, 원본 메시 보존,
  G-code 내부 MD5, 재료 배정, 접촉면, 실제 압출 동작, 파일 SHA256 확인.
- [왼쪽 결과](left-result.json), [오른쪽 결과](right-result.json).
- CLI 렌더 초기화 실패로 미리보기 썸네일이 없고 첫 레이어 시간 메타데이터는 유효한
  시간 추정으로 쓰지 않는다. 위 예상 시간은 native slicer의 전체 출력 추정값이다.
- 슬라이서 로그에는 ZFiller 진단과 제조사 종료 코드 `T65279/T65535`에 대한 분석기
  진단이 있었다. 종료 G-code를 임의 수정하지 않았다. 실제 출력 품질 검증은 아직 없다.

## 로컬 전송 해결 및 출력 전 검수

일반 FTPS 경로에서는 디렉터리 생성이 550, 업로드가 553으로 거부됐다.
Bambu Studio 공개 소스에서 사용하는 **port 6000의 인증된 FileTransfer API**로
전환하여 내부 저장소 `emmc`에 전송했다. OS 라우팅/VPN 설정은 변경하지 않았고,
프린터 연결에만 LAN 인터페이스를 지정했다.

앞서 403이었던 공식 plugin 다운로드는 Bambu Studio의 클라이언트 헤더를 포함한
curl 요청으로 200 응답을 받았다. 응답에 제시된 공식 CDN에서 plugin 02.08.02.54를
다운로드했다. [전송 영수증](transfer-receipt.json)에 출처·해시와 결과를 보관했다.

좌우 파일 모두 업로드 후 프린터 파일 목록에서 이름·크기를 확인하고 다시 내려받았다.
다운로드 파일의 **SHA-256이 원본과 각각 일치**한다. 파일은 내부 저장소의
`/userdata/model/history/`에 있으며, 파일명 끝의 해시로 검수 파일을 구별한다.
기존 파일을 삭제하지 않았다.

- 오른쪽: `maru60-bottom-centered-right-petg.gcode_2d6b95af4f.3mf`
- 왼쪽: `maru60-bottom-centered-left-petg-pla.gcode_8c17e150a5.3mf`

전송 후 조회는 이전 `RightHalf` 작업의 `FINISH`, 노즐·베드 목표 온도 0, 오류 없음이다.
이것은 새 출력이 완료됐다는 뜻이 아니다. **사용자 검수 승인 전에는 시작하지 않는다.**
우선 오른쪽 하판을 PETG/AMS 슬롯 3, 위 설정으로 약 3시간 36분 출력하는 안을 제시한다.
왼쪽은 별도 베드 비움 확인과 출력 전 검수 후 시작한다.
접근 코드·인증 정보·전체 기기 상태는 이 폴더에 보관하지 않는다.

전송 전용 [lan_transfer.py](lan_transfer.py)는 저장소 조회·파일 업로드·다운로드만 지원한다.
MQTT, 출력 시작, 히터, 이동 명령은 구현하지 않았다. SDK의 프로세스 종료 처리에서
발생한 충돌을 피하기 위해 각 작업을 독립 프로세스로 실행하고, 결과 저장·소켓 종료 후
프로세스를 종료한다. 공식 SDK의 네트워크 에이전트 초기화에 필요한 C++ 문자열 ABI만
[network_bootstrap.cpp](network_bootstrap.cpp)에서 연결한다.

```sh
g++ -shared -fPIC -O2 network_bootstrap.cpp -o /private/cache/transfer-bootstrap.so -ldl
python3 lan_transfer.py \
  --host PRINTER_IP --interface LAN_INTERFACE \
  --plugin-dir /private/cache/network-plugin \
  --bootstrap-library /private/cache/transfer-bootstrap.so \
  --secret-file /private/secure/access-code \
  --report /private/cache/storage-result.json capabilities
```

`capabilities` 대신 `list`, `upload FILE`, 또는
`download REMOTE_PATH LOCAL_PATH --expected-sha256 SHA256`을 사용한다.
다운로드는 해시가 일치해야 파일을 저장하고, 기존 로컬 파일은 덮어쓰지 않는다.
모든 결과는 `--report` 파일로 기록한다. SDK가 비밀번호를 포함한 URL을 출력할 수 있어
native stdout/stderr는 버린다. plugin 바이너리와 보안 입력 파일은 저장소에 포함하지 않는다.

## 재현

`profiles/`는 적용한 설정이다. native 프로젝트를 먼저 내보낸 뒤
`prepare_native_left.py`로 서포트와 plate별 수동 노즐 배정을 적용한다.
`left-native-manual.3mf`는 실제 슬라이싱 입력 프로젝트다.
`left-native.3mf`와 `left-usb-support-painted.3mf`는 그 처리에 사용한 중간 입력으로,
직접 출력용 파일이 아니다.

```sh
python3 prepare_native_left.py left-native.3mf left-usb-support-painted.3mf rebuilt-left.3mf
python3 validate_jobs.py
```

Bambu Studio CLI의 machine model ID 조회 경로가 `profiles/BBL/machine_full/`이어서,
공식 배포의 `machine/Bambu Lab X2D.json`을 그 위치에 그대로 복사해 모델 ID 누락을 해결했다.
그 후 왼쪽 입력 프로젝트를 같은 machine 설정과 함께 다시 슬라이스했다.
프로젝트 로딩 이후 재료·공정 설정을 다시 덮으면 flush matrix와 노즐 배정이 재계산될 수
있으므로 재생성 후에도 `validate_jobs.py`에 해당하는 검증을 수행한다.

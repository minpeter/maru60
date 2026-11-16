# X2D 원격 출력 시작 실패 원인 조사

**해결 확인 — 2026-11-16 10:09 KST:** 사용자가 제안한 LAN/개발자 설정을 켠 뒤
`fun=44029FD1930F9CB7`로 바뀌어 명령 서명 요구 비트가 해제됐다. 동일한 파일과
AMS 2번 흰색 PLA 설정으로 보낸 직접 MQTT 시작 명령이 `SUCCESS` / 오류 0으로
수락됐다. `PREPARE` 진입과 별도 조회의 `RUNNING`, 베드 목표 55°C를 확인했다.
현재 인증 차단은 해결됐으며 출력 작업이 시작됐다. 출력 완료·실물 검증은 아직 아니다.
[성공한 재시도 증거](print-start-retry-after-lan-mode-receipt.json).
아래 내용은 설정 변경 전의 조사 기록이다.

2026-11-16. Bambu Studio 공개 소스·공식 안내, OrcaSlicer 이슈와 저장된 실제
프린터 응답을 대조했다. 이번 조사는 출력 명령이나 프린터 설정을 변경하지 않았다.

## 확인된 원인

직접 MQTT 시작은 **명령 서명 검증 단계에서 거부**된다. 접근 코드로 MQTT에
접속하고 상태를 읽는 권한과 출력 시작 명령의 인증은 별개다. 직접 보낸
`project_file` 요청에는 명령 서명이 없으며, 프린터가
`mqtt message verify failed`, `84033543` (`0x05024007`)로 응답했다.

- 프린터: Bambu Lab X2D, 펌웨어 `01.02.00.00`.
- 07:58 KST 재시도 직전: `IDLE`, HMS 없음, 노즐·베드 목표 0°C,
  AMS 건조 잔여 0분, AMS 온도 25.7°C.
- 상태의 `fun = 44029FD1B30F9CB7`.
  `int(fun, 16) & 0x20000000 == 0x20000000`로 서명 요구 비트가 켜져 있다.
  이 비트의 의미는 Home Assistant Bambu 통합의 공개 구현으로 교차 확인했다.
  프린터 화면에서 LAN Only/Developer Mode 토글 자체를 확인한 것은 아니다.
- 거부 후 HMS `0500-0500-0001-0007`도 기록되었다. Bambu의 X2D 계열
  `hms_ko_20P.json`은 이를 “MQTT 명령 확인에 실패했습니다. Studio(네트워크
  플러그인 포함) 또는 Handy를 최신 버전으로 업데이트한 다음 소프트웨어를
  다시 시작하고 다시 시도하십시오.”라고 정의한다.

파일 전송 및 왕복 SHA256 검증은 이미 성공했다. 이는 파일을 읽고 쓸 수 있음을
입증하지만 원격 시작 명령의 인증 성공까지 뜻하지는 않는다. 현재 관찰된 거부를
파일 내용·재료·AMS 슬롯 변경으로 해결할 근거는 없다.

## AMS 건조 가설

건조 중 출력이 막히는 X2D 사례는 실제로 존재한다. OrcaSlicer PR #17423은
`84066320` (`0x0502C010`) 응답과, 건조 종료 후 같은 작업의 성공을 보고한다.
Bambu 공식 오류 설명은 “전력 제한으로 인해 AMS 건조 중에는 출력 또는 보정을
실행할 수 없습니다. 건조를 중단하거나 전원 어댑터를 연결하여 계속 진행하세요.”다.
해당 PR은 조사 시점에 아직 병합되지 않았다.

우리 재시도는 건조 잔여 0분에서도 `84033543`으로 거부됐다. 따라서 **이번에
확인한 직접 원인은 명령 인증 실패**다. 이전 건조 중에도 인증을 통과했다면 별도의
전력 제한에 걸렸을지는 확인하지 못했다.

## 공식 모듈과 공식 앱 시도의 해석 정정

- `-4`는 일반 메시지 전송 실패, `-4030`은 로컬 출력 MQTT 메시지 전송 실패다.
  이 코드만으로 서명, 접속 상태, 인증서 중 어느 세부 조건이 실패했는지는
  구분할 수 없다. `-26`이 별도의 `BAMBU_NETWORK_SIGNED_ERROR`다.
- 공식 정책은 네트워크 플러그인도 제한 API를 호출하는 **프로그램의 서명**을
  검사한다고 명시한다. 공식 `.so`를 자체 Python/C++ 어댑터에서 호출한 것은
  정상 인증된 공식 Studio 실행과 같은 검증이 아니다.
- 기존 어댑터의 `official_prepare_cert()`에 함수명 오류가 있었다. Studio의
  C++ 메서드 `check_cert()`가 찾는 실제 심볼은 `bambu_network_update_cert`인데,
  어댑터는 `bambu_network_check_cert`를 찾았다. 따라서 기존 `-999`를 근거로
  “공식 모듈에 인증서 함수가 없다”고 단정한 판단은 철회한다. 이 값은 어댑터의
  자체 반환값이며 제조사 오류 코드가 아니다. 함수명은 수정하고 C++ 구문 검사를
  통과했지만 공유 라이브러리를 다시 빌드하거나 인증서 설치·출력 실행은 하지 않았다.
- 임시 공식 Studio는 “The printer has already been bound.”로 연결 단계에서
  막혔다. 그 인스턴스에 기존 연결 계정 로그인이 없었으므로, **정상 로그인·연결된
  공식 Studio의 출력까지 실패했다고 볼 수 없다**.

기존 receipt는 당시 결과로 보존하고 `dispatch-receipt.json`에 해석 정정을 연결했다.

## 해결 경로

1. 현재 클라우드 사용을 유지하려면 프린터가 연결된 계정으로 공식 Bambu Studio
   또는 Bambu Connect에 연결하고, 준비된 G-code 3MF를 AMS 2번 흰색 PLA로 시작한다.
   접근 코드만 입력해 기존 프린터를 새 계정에 바인딩하려는 절차와 구분해야 한다.
2. 직접 LAN 자동화나 Orca의 직접 제어를 사용하려면 프린터 화면의
   **LAN Only + Developer Mode**를 확인한다. Bambu 공식 안내는 두 단계를
   별도로 요구한다. LAN Only 전환 시 Handy/클라우드 원격 기능을 사용할 수 없으므로
   현재 사용 방식에 맞춰 선택해야 한다. 설정은 이번 조사에서 변경하지 않았다.
   변경 후에는 새 상태에서 서명 요구 비트, 접근 코드, 대기 상태와 재료를 확인한다.

Orca 설치만으로 서명 요구가 없어지지는 않는다. X2D에는 별도로 내부 저장소 경로
처리 문제도 보고됐으나, 그 사례의 `0500-4002`와 현재 `0502-4007`은 구분해야 한다.
인증을 해결한 뒤 다른 오류가 나오면 그때 별도로 진단한다.

## 추가 워크어라운드 조사 — 2026-11-16

앞의 두 해결 경로는 공식 앱의 일반적인 연결 방식이다. 비공식 구현까지 포함하면
다음 대안이 있다. 이번 추가 조사에서 출력 명령·프린터 설정·플러그인은 변경하지 않았다.

- **Open Bamboo Networking (OBN) v2.3.0:** 공식 네트워크 모듈의 공개 소스 대체품.
  유효한 `slicer_key.pem`, `slicer_cert.pem`, `slicer_crl.pem`을 제공하면 Developer
  Mode가 꺼진 프린터에 서명된 명령을 보낼 수 있다고 문서화되어 있다. 릴리스에는
  Developer Mode가 꺼진 상태에서 저장소 파일을 출력하는 기능의 수정도 포함된다.
  `src/print_job.cpp::run_sdcard_print_job`은 저장된 파일에 대한 LAN MQTT 시작을
  구현하며 해당 함수 자체에 클라우드 로그인 검사는 없다. 다만 키·인증서 확보,
  인증서 등록, LAN 연결 및 실제 X2D 수락까지 모두 성공해야 하므로 **서버 무로그인
  자동 출력의 후보**이지 현재 검증된 해결책은 아니다. 클라우드 출력 경로는 별도로
  계정 로그인을 요구한다. 이 플러그인의 `cloud_print=lan_only` 설정은 전송 경로
  설정이며 프린터 화면의 LAN Only 모드 토글과 다르다.
- **이미 로그인한 PC의 공식 Studio를 출력 중계로 사용:** 그런 PC가 있다면 서버에서
  만든 G-code를 그 PC로 전달하고 기존 공식 앱 세션으로 시작할 수 있다. 서버에
  계정을 추가하지 않고 Handy도 유지할 수 있으나, 해당 PC가 켜져 있어야 한다.
  현재 로그인된 다른 PC가 있는지는 이번 조사에서 확인하지 않았다.
- **서버에서 파일 전송 후 프린터 화면에서 시작:** 이번 파일은 이미 전송·해시 검증을
  마쳤으므로 프린터 저장소에서 선택해 AMS 2번 흰색 PLA로 시작하는 경로다. 계정
  재로그인·프린터 모드 변경이 필요 없지만 시작 버튼은 사람이 누른다.

OBN 기본 모드의 "로그인 없이 LAN 사용" 안내는 Developer Mode 경로와 함께 읽어야
한다. 플러그인 설치만으로 현재 프린터의 서명 요구가 사라지지는 않는다. 현재 서버의
새 Studio 프로필과 이전 임시 프로필·SDK 상태 디렉터리에서는 PEM/CRT/KEY/CER
파일의 존재 여부만 확인했으며, 사용할 수 있는 외부 서명 키·인증서 파일은 찾지 못했다.
이는 공식 플러그인 내부에도 키가 없다는 의미는 아니다. 키 추출은 수행하지 않았다.

X2D `01.02.00.00`에서 OBN으로 서명한 출력도 거부된 보고가 있고, 같은 이슈에는
플러그인 업데이트와 설정 변경 후 성공했다는 후속 보고도 있다. 성공 보고의 기종은
명확하지 않으므로 우리 X2D에서 해결됐다고 추정하지 않는다. Orca 통합 PR #15812는
여전히 미병합이며, 그 PR의 실제 검증 기종은 P1S다.

Bambu Connect의 공식 문서 역시 계정 로그인 또는 LAN 모드 프린터 연결을 안내하므로
앱을 Connect로 바꾸는 것만으로 현재 조건이 해결된다는 근거는 없다.

- [OBN v2.3.0 공식 저장소 릴리스](https://github.com/ClusterM/open-bamboo-networking/releases/tag/v2.3.0)
- [OBN Option B 및 필수 서명 자격정보](https://github.com/ClusterM/open-bamboo-networking/tree/v2.3.0#option-b-cloud-mode-without-developer-mode)
- [OBN 저장소 파일 출력 구현](https://github.com/ClusterM/open-bamboo-networking/blob/v2.3.0/src/print_job.cpp#L635)
- [X2D 동일 펌웨어의 OBN 출력 실패 보고](https://github.com/ClusterM/open-bamboo-networking/issues/101#issuecomment-6156718889)
- [Orca OBN 통합 PR: P1S 검증, 조사 시점 미병합](https://github.com/OrcaSlicer/OrcaSlicer/pull/15812)
- [Bambu Connect 공식 안내](https://wiki.bambulab.com/en/software/bambu-connect)

## 근거

- [실제 재시도 응답](print-start-retry-after-drying-receipt.json)
- [서명 요구 비트·공식 오류 설명 추출 기록](auth-diagnosis-evidence.json)
- [Bambu 공식 인증 정책: 출력 시작, 플러그인 호출자 서명 검사](https://blog.bambulab.com/firmware-update-introducing-new-authorization-control-system-2/)
- [Bambu 공식 Developer Mode 활성화 안내](https://wiki.bambulab.com/en/knowledge-sharing/enable-developer-mode)
- [Bambu Studio X2D 계열 한국어 HMS](https://github.com/bambulab/BambuStudio/blob/930fe93851afbc76b1c64dd37d8728b6a9afc89c/resources/hms/hms_ko_20P.json#L15878)
- [Bambu Studio 네트워크 오류 코드 정의](https://github.com/bambulab/BambuStudio/blob/930fe93851afbc76b1c64dd37d8728b6a9afc89c/src/slic3r/Utils/bambu_networking.hpp#L126)
- [Bambu Studio 인증서 함수 심볼](https://github.com/bambulab/BambuStudio/blob/930fe93851afbc76b1c64dd37d8728b6a9afc89c/src/slic3r/Utils/NetworkAgent.cpp#L338)
- [Home Assistant Bambu 서명 요구 비트 정의](https://github.com/greghesp/ha-bambulab/blob/a939068e7cb32cfa555a8304ac52f968cccc95f7/custom_components/bambu_lab/pybambu/const.py#L347)
- [OrcaSlicer: X2D AMS 건조 중 시작 거부와 오류 표시 수정 PR](https://github.com/OrcaSlicer/OrcaSlicer/pull/17423)
- [OrcaSlicer: 최근 X2D 서명 오류 보고 및 공식 Studio 성공 보고](https://github.com/OrcaSlicer/OrcaSlicer/issues/17295#issuecomment-6664110865)
- [OrcaSlicer: X2D 내부 저장소 경로 문제](https://github.com/OrcaSlicer/OrcaSlicer/issues/13826)

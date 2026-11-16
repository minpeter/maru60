# 서버의 Bambu Studio

2026-11-16, workstation (Ubuntu 26.04 x86_64)에 공식 Bambu Studio
**2.9.1.70**을 사용자 설치했다. GitHub 공식 릴리스의 Ubuntu 24 AppImage를
다운로드하고 공개 SHA256과 일치함을 확인했다.

## 화면 접속

개인 PC에서 서버로 SSH 터널을 열고, 터미널을 유지한다.

```sh
ssh -N -L 6088:127.0.0.1:6088 minpeter@100.110.125.12
```

브라우저에서 <http://127.0.0.1:6088/vnc.html?autoconnect=1&resize=scale>을 연다.
서버의 공식 Studio 창을 직접 조작할 수 있다. noVNC와 VNC는 서버의
`127.0.0.1`에만 바인딩되어 있으며, 접속은 기존 SSH 인증을 사용한다.

Studio에서 **이미 프린터가 연결된 Bambu 계정**으로 로그인한다. 이번 설치는
로그인·프린터 연결·출력 성공까지 검증한 것은 아니다. 계정 입력은 원격 화면에서
직접 할 수 있고, 계정 정보가 필요한 자동 작업에는 별도의 보안 입력을 사용한다.

## 실행과 종료

서버에서:

```sh
systemctl --user start bambu-studio-server
systemctl --user status bambu-studio-server
systemctl --user stop bambu-studio-server
```

설치 직후 화면 서비스는 실행했다. 재부팅 시 자동 시작은 설정하지 않았다.
로그인과 사용자 설정은 서비스 종료 후에도 아래 프로필에 남는다.
Studio 창을 닫으면 원격 화면 세션도 종료되며, 위 start 명령으로 다시 연다.

## 설치 경로

- 프로그램: `~/.local/opt/bambu-studio/2.9.1.70/`
- 현재 버전 링크: `~/.local/opt/bambu-studio/current`
- 실행 명령: `~/.local/bin/bambu-studio`
- 사용자 프로필: `~/.local/share/bambu-studio-server/` (권한 0700)
- 비공개 로그: `~/.local/state/bambu-studio-server/` (권한 0700)
- 서비스: `~/.config/systemd/user/bambu-studio-server.service`
- 설치 출처·해시: `~/.local/opt/bambu-studio/2.9.1.70/install-receipt.json`

화면은 Xvfb, Openbox, x11vnc, noVNC/websockify로 제공한다. 기본 실행은
소프트웨어 렌더링이며, 기존 캐시의 Ubuntu WebKit/JavaScriptCore 호환 라이브러리를
설치 디렉터리에 복사했다. 배포본의 실행 파일은 수정하지 않았다. 예전 실험용
네트워크 모듈·사용자 프로필을 가져오지 않고 Studio 초기 설정에서 공식 네트워크
플러그인을 설치했다. X2D 프린터 프로필, Asia-Pacific 로그인 지역을 선택했고,
선택적 사용 통계 전송은 건너뛰었다. 이전 `LD_PRELOAD` 프린터 우회 라이브러리도
사용하지 않는다. GUI와 로그인 페이지, noVNC HTTP 및 WebSocket→VNC 연결을 확인했다.

서버에서 `192.168.0.13`의 기본 경로는 Tailscale 서브넷 경로다. 이전 직접 LAN
실험은 `ens18`에 연결을 바인딩했으나, 이번 설치는 시스템 경로나 프린터 네트워크
모드를 변경하지 않았다. 로그인 후 로컬 경로가 실패한다면 클라우드 전송과 구분해
진단한다.

## 준비된 출력 파일

[흰색 PLA 쿠폰 G-code 3MF](../rendering/luban32-fit-coupon-20261115/slicing-pla-infill5-20261116/maru60-luban32-coupon-white-pla-infill5.gcode.3mf).
기존 슬라이싱 파일은 변경하지 않았다. 출력 시작 시 프린터 대기 상태와
AMS 2번 흰색 PLA를 다시 확인한다.

[공식 릴리스](https://github.com/bambulab/BambuStudio/releases/tag/v02.09.01.70)
SHA256: `668dabb1be53c758189ed6bc89935285dea5e0af46216546b1bafd6882e9aff0`.

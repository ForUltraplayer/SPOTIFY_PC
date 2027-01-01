<h1 align="center">Spotify-ex (SPOTIFY_PC)</h1>

<p align="center">
  <strong>SpotX · Spicetify · ivLyrics 기반으로 일본어 가사 한글 발음과 YouTube 링크 재생을 더한 Windows용 Spotify 패치</strong>
</p>

<p align="center">
  <a href="https://github.com/ForUltraplayer/SPOTIFY_PC/releases/latest"><img src="https://img.shields.io/github/v/release/ForUltraplayer/SPOTIFY_PC?label=Release&color=22c55e" alt="Latest Release"></a>
  <img src="https://img.shields.io/badge/Platform-Windows%2011%20x64-0078D4" alt="Windows 11 x64">
  <img src="https://img.shields.io/badge/Stack-SpotX%20%C2%B7%20Spicetify%20%C2%B7%20ivLyrics-1DB954" alt="SpotX, Spicetify, ivLyrics">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPL--3.0--or--later-blue" alt="GPL-3.0-or-later License"></a>
</p>

<p align="center">
  한국어 · <a href="README.en.md">English</a><br>
  <a href="#특징">특징</a> ·
  <a href="#설치">설치</a> ·
  <a href="#빠른-시작">빠른 시작</a> ·
  <a href="#데스크톱-가사창">데스크톱 가사창</a> ·
  <a href="#문제-해결">문제 해결</a> ·
  <a href="#세부-레퍼런스">세부 레퍼런스</a> ·
  <a href="#개발">개발</a> ·
  <a href="#면책">면책</a>
</p>

---

Spotify 데스크톱 가사 화면에 일본어 노래의 한글 발음을 함께 띄워 주는 Windows용 통합 설치본입니다. 한음과 나무위키에 올라와 있는 한글 발음을 가져와 Spotify 가사와 줄 단위로 맞추며, YouTube 링크와 Android **Myspoti-ex** 확장도 같은 재생목록에서 쓸 수 있습니다.

[SpotX](https://github.com/SpotX-Official/SpotX) · [Spicetify](https://github.com/spicetify/cli) · [ivLyrics](https://github.com/ivLis-Studio/ivLyrics)를 기반으로 하며, 현재 공개 버전은 **`1.0.3`**입니다. Android 버전은 [SPOTIFY_ANDROID](https://github.com/ForUltraplayer/SPOTIFY_ANDROID)에서 받을 수 있습니다.

> [!WARNING]
> **비공식 취미 프로젝트**: 유지보수와 업데이트를 보장하지 않습니다. 사용 전 아래 [면책](#면책) 내용을 먼저 읽어 주세요. 또한 `0.9.0`부터 앱 이름이 **Spotify-ex**로 바뀌었으므로, 기존에 작업 표시줄이나 시작 화면에 고정한 아이콘은 새 **Spotify-ex** 바로가기로 다시 고정해 주세요.

> [!IMPORTANT]
> 일반 Spotify 바로가기로 열면 한글 발음과 YouTube 곡이 동작하지 않습니다. 반드시 바탕화면의 **Spotify-ex** 바로가기로 실행하세요. `0.7.11`부터는 Spotify의 「로그인 후 자동 실행」이 켜져 있으면, 바로가기로 한 번 실행한 뒤부터 Windows 시작 때도 한글 가사로 열립니다.

## 특징

- **한음 · 나무위키 한글 발음 매칭**: Spotify 가사와 줄 단위로 맞추며 일본어 줄의 85% 이상 일치할 때만 사용합니다. 한 번 찾은 자료는 캐시에 기억해 다음 재생 때 바로 표시하고, 못 찾으면 `feat.` 제거 · 대표 가수 · 커버곡 원곡 등으로 재검색합니다(조회 실패 시 2초 간격 최대 3회 재시도).
- **오프라인 사전 자동 발음 · 싱크 조절**: 자료에 없는 줄을 사전으로 변환합니다(기본 꺼짐, 한음 · 나무위키 표기 관례 적용). 자료 사이트가 응답하지 않아 만든 자동 발음은 10분 이상 지난 뒤 다시 들을 때 재조회합니다(계속 실패 시 최대 24시간 간격). 곡별 초 단위 가사 싱크 조절과 되돌리기를 지원합니다.
- **YouTube 링크 재생**: YouTube 링크를 Spotify 곡과 같은 목록에서 재생하고 파일로 내보내거나 가져올 수 있습니다(Myspoti-ex 목록 포함). 음원 스트리밍과 영상 플레이어를 전환하며, 기존 재생바 · ivLyrics 가사 · Spotify 볼륨 곡선과 음량을 공유합니다.
- **Myspoti-ex 확장 연동**: 프로필 메뉴의 **확장 관리**에서 Myspoti와 같은 스토어로 확장을 설치합니다. ISRC 전달, 로그인이 필요한 확장(Mornye · FLAC Bridge 등, WebView2 창), Tidal 계열(DASH) 및 WMF Progressive AAC → PCM WAV 디코딩, 재생바 소스 · 음질 · 미연결 사유 표시를 지원합니다.
- **올인원 설치 · 자동 업데이트 · 다국어**: Python과 Node가 설치 파일에 포함되어 Spotify · SpotX · Python 사전 설치가 필요 없습니다. 4시간 간격 업데이트 확인, 설치 실패 시 이전 상태 복원, 곡 제목 복사(우클릭 · 곡 메뉴 · 프로필 메뉴)를 제공하며, 비한국어 Spotify/Windows 환경에서는 영어로 표시합니다.

## 설치

Spotify, SpotX, Python을 미리 설치해 둘 필요는 없습니다.

1. [GitHub Releases](https://github.com/ForUltraplayer/SPOTIFY_PC/releases/tag/v1.0.3)에서 `SpotifyHangul-1.0.3-Setup.exe`를 내려받아 **관리자 권한 없이 일반 더블클릭**으로 실행합니다.
2. 설치 폴더를 선택합니다. 기본값은 `%LOCALAPPDATA%\Programs\SpotifyHangul`입니다.
3. 설치 중 공식 Spotify 파일(약 150 MB)을 내려받습니다.

실행 파일에는 코드 서명이 없습니다.

## 빠른 시작

1. 바탕화면의 **Spotify-ex** 바로가기로 실행합니다.
2. Spotify에서 **ivLyrics** 화면을 엽니다.
3. ivLyrics 설정에서 원문 표시와 한글 발음 표시를 켭니다.

곡별 자료 주소 지정이나 자동 발음 설정은 오른쪽 위 프로필 메뉴의 **한글 발음 자료**에서 바꿀 수 있습니다.

## 데스크톱 가사창

데스크톱 가사창(오버레이)은 별도로 설치합니다.

1. [ivLyrics-overlay 포크 릴리스](https://github.com/ForUltraplayer/ivLyrics-overlay/releases/latest)에서 재생 버튼을 추가한 수정본 설치 파일(`lyrics-plus-overlay_…_x64-setup.exe`)을 내려받아 설치합니다.
2. ivLyrics 설정의 **일반 > 데스크탑 오버레이 사용**을 켭니다.

켜 두면 가사 화면이나 YouTube 곡의 「가사 열기」를 누를 때 가사창이 자동으로 실행됩니다. 원본 오버레이 저장소에는 라이선스가 명시돼 있지 않으며, 구성 요소별 안내는 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)를 참고하세요.

## 문제 해결

### 업데이트 및 제거

- **자동 업데이트**: 바로가기로 실행할 때 마지막 확인에서 4시간 이상 지났으면 새 버전을 확인합니다. 새 버전이 있으면 먼저 물어보고, 「예」를 누르면 내려받은 뒤 Spotify를 닫고 설치해 다시 실행합니다. 프로필 메뉴의 「업데이트 확인」으로 바로 확인할 수도 있습니다.
- **수동 설치 · 업데이트**: Spotify와 가사창을 종료한 뒤 `SpotifyHangul-1.0.3-Setup.exe`를 같은 폴더에 다시 설치합니다.
- **제거**: Windows 설정 > 앱 > 설치된 앱에서 **Spotify-ex**를 제거합니다. 기존 Spotify와 발음 캐시는 남습니다.

패치를 유지하기 위해 통합 Spotify 자체의 자동 업데이트는 막아 둡니다. Spotify 버전은 새 설치본을 통해 올라갑니다.

### 설치 · 실행이 되지 않을 때

- **관리자 권한으로 실행하지 마세요**: 우클릭 「관리자 권한으로 실행」이나 파일 속성 > 호환성 탭의 「관리자 권한으로 이 프로그램 실행」을 켜면 Spicetify 적용 단계에서 설치가 실패합니다. UAC를 끈 PC처럼 모든 프로그램이 관리자 권한으로 실행되는 환경도 같은 이유로 실패할 수 있습니다(아직 대응 전).
- **확장 탭이 「읽는 중…」에서 멈추거나 확장 설치가 실패할 때**: 광고 차단 · 보안 프로그램이 PC 내부 연결(`127.0.0.1`)을 검사하는지 확인하세요. AdGuard는 `0.9.1`부터 켠 채로 쓸 수 있으며, 다른 프로그램에서 같은 증상이 나면 `127.0.0.1`을 검사 대상에서 제외하세요.
- **문제 신고**: [이슈](https://github.com/ForUltraplayer/SPOTIFY_PC/issues)에 제보해 주세요. 설치에 실패했다면 설치 폴더 옆 `.SpotifyHangul-update-…` 폴더(기본 경로: `%LOCALAPPDATA%\Programs`)의 `failure.txt`를 함께 첨부해 주세요. 파일에 Windows 사용자 이름이 들어 있을 수 있으므로 원하지 않으면 지우고 올려도 됩니다.

## 세부 레퍼런스

<details>
<summary><strong>알려진 문제 · 테스트 환경 · 저장 데이터</strong></summary>

- **테스트 환경**: Windows 11 x64 / Spotify 1.3.9.2055 / Spicetify 2.46.7 / ivLyrics 7.1.17
- **발음 캐시**: `%LOCALAPPDATA%\ivLyricsHangul\` (최대 500곡, 30일 보관, 업데이트 · 제거 시 유지)
- **알려진 문제**:
  - 한글 발음 자료가 없는 곡은 표시되지 않습니다.
  - 자동 발음은 실제 노래의 한자 읽기와 다를 수 있습니다.
  - YouTube 영상 모드는 영상 플레이어의 최소 볼륨보다 작게 줄일 수 없어, 슬라이더를 아주 낮게 두면 Spotify 곡보다 크게 들릴 수 있습니다.
  - Spotify · Spicetify 업데이트로 호환성이 깨질 수 있습니다.
  - 깨끗한 다른 PC의 첫 실행, Windows 10과 ARM64, Store판 Spotify와의 공존은 확인하지 않았습니다.
- **세부 문서**: [YouTube 연결 안내](docs/YOUTUBE_LINKS.md) · [운영 안내](docs/OPERATIONS.md) · [검증 기록](docs/VERIFICATION.md) · [통합 구조](docs/SPOTX_INTEGRATION.md) · [배포 준비](docs/DISTRIBUTION_PLAN.md)

</details>

<details>
<summary><strong>이전 버전에서 올라올 때</strong></summary>

- `0.6.0`, `0.6.1`, `0.6.3`에서도 중간 버전 없이 바로 업데이트할 수 있습니다. `0.6.3`에서 처음 올라올 때는 공식 Spotify 파일 약 150 MB를 추가로 내려받습니다.
- `0.7.3` 이하는 묻지 않고 8시간 간격으로 조용히 내려받아 다음 실행 전에 적용합니다.
- `0.7.0`부터 업데이터는 GitHub의 시험판(prerelease) 표시가 없는 릴리스만 선택합니다.
- `0.7.0`에 포함됐던 데스크톱 가사창은 업데이트 때 설치 폴더에서 제거되며, 따로 설치해 둔 가사창은 그대로 둡니다.

</details>

<details>
<summary><strong>버전별 변경 내역 (0.7.2 – 1.0.3)</strong></summary>

- `1.0.3`: Spotify 1.3.14.3042 · Spicetify 2.47.0 · SpotX 최신(`33feb06`) 적용(기존 설치는 업데이트 때 Spotify를 새로 내려받아 다시 패치함, ivLyrics는 7.1.17 유지)
- `1.0.2`: 나무위키 · 한음이 응답하지 않아 만든 자동 발음의 자동 재조회(10분 뒤부터, 계속 실패하면 최대 24시간 간격) 추가, 내장 yt-dlp 2026.12.12 적용
- `1.0.1`: 내장 Node.js 24.24.0 · yt-dlp 2026.12.06 · yt-dlp-ejs 0.9.0과 확장 실행기 2.4.1-hangul.6 적용, 확장 비동기 일괄 스캔 · 20종 미연결 사유 · 설정 혼합 저장 · 한글 발음 즉시 재조회 추가, PatternedBlowfish 실행기 복호화 중계 · 동적 코덱 감지 · Windows Media Foundation Progressive AAC → PCM WAV 디코딩 지원
- `1.0.0`: 한글 발음 자료 설정 자동 저장(체크 항목은 즉시, 주소는 Enter · 입력란 이탈 · 창 닫힘 시)과 설정 저장 버튼 제거, 확장 음원 첫 주소의 내부 주소 요청 차단, Spotify 설치 파일 공식 주소 실패 시 미러로 재시도
- `0.9.10`: ivLyrics 버전 상한 해제(원작자가 LGPL-2.1로 복원, 이번 버전은 7.1.17 유지), 확장 실행용 Java를 보안 수정판 21.0.13.1+2로 교체
- `0.9.9`: 한글 발음 자료 조회 개선. 장음 기호(ー)가 든 발음 인식, 「제목(가수)」 문서 우선 조회, 괄호 꼬리표 제외 제목 조회, 로마자 제목(예: Gira Gira)과 가수 문서 곡명 대조, 예전 자동 발음 결과 1회 재조회
- `0.9.8`: ivLyrics 7.1.17(마지막 LGPL-2.1 릴리스)과 yt-dlp 2026.11.23 적용, 라이선스 변경으로 이후 ivLyrics 버전 미포함
- `0.9.7`: ivLyrics 7.1.14 적용. 확장 음원으로 전환한 뒤 하단 재생바가 실제 재생 상태를 표시하도록 수정
- `0.9.6`: Spotify 1.3.9.2055, SpotX 최신(d85794f), Spicetify 2.46.7, ivLyrics 7.1.13, Node.js 24.22.3 적용. 기존 설치는 업데이트 때 Spotify를 새로 내려받아 다시 패치함
- `0.9.5`: Spotify 1.3.8.620, SpotX 최신(e94afec), ivLyrics 7.1.6 적용. 기존 설치는 업데이트 때 Spotify를 새로 내려받아 다시 패치함
- `0.9.4`: Spotify가 공식 설치 파일을 새 버전으로 바꾼 뒤 새 설치가 「Spotify 설치 파일 크기가 다릅니다」로 실패하던 문제 수정. 공식 파일이 검증 버전과 다르면 미러에서 같은 버전을 받아 크기, SHA-256, Spotify 서명을 확인
- `0.9.3`: 혼합 목록 셔플 수정. Spotify 셔플 설정을 그대로 따르고, 모든 곡을 한 번씩 재생한 뒤 다시 섞음. 혼합 목록의 스마트 셔플은 목록 안의 곡만 섞으며 안내를 한 번 표시
- `0.9.2`: ivLyrics 7.1.2 적용
- `0.9.1`: AdGuard 같은 광고 차단 · 보안 프로그램이 PC 안의 연결을 검사할 때 확장 탭이 "읽는 중…"에서 멈추고 확장 설치가 실패하던 문제 수정
- `0.9.0`: 앱 이름을 Spotify-ex로 변경(바로가기와 시작 메뉴를 새 이름으로 다시 만들고 옛 바로가기는 정리, 고정 아이콘은 다시 고정 필요)
- `0.9.0`: Spotify가 한국어가 아니면 한글 가사 설정, 가사 싱크, YouTube 링크 음악 화면과 도우미 · 설치 안내를 영어로 표시
- `0.8.1`: 오래 켜 두면 Spotify 화면이 검게 되고 재생이 멈추던 문제(재생 상태 응답을 닫지 않아 화면 프로세스 자원이 분당 120개씩 쌓임) 수정
- `0.8.1`: 가사 화면을 여닫을 때 메모리가 쌓이던 문제와 다른 언어 Spotify에서 YouTube 재생 중 셔플 · 기기 연결 버튼이 동작하지 않던 문제 수정
- `0.8.0`: YouTube · Spotify 혼합 플레이리스트의 Spotify 곡도 확장 음원으로 재생하고, 곡마다 ISRC를 확장에 보내 더 많은 곡을 찾음
- `0.8.0`: Mornye, FLAC Bridge처럼 로그인이 필요한 확장을 연결하고(WebView2 창), Tidal 계열(DASH) 음원을 재생
- `0.8.0`: 확장에서 곡을 못 찾으면 음질 줄에 이유를 표시하고, 재생 상세 정보에 「다시 찾기」 추가
- `0.8.0`: 휴대폰(Myspoti-ex)에서 내보낸 목록 파일 가져오기, 확장 관리 탭을 누를 때 창이 닫히던 문제 수정
- `0.7.12`: 안드로이드 Myspoti(Myspoti-ex)의 확장을 PC에서 사용. 프로필 메뉴의 「확장 관리」에서 Myspoti와 같은 스토어로 설치하고, 재생바에서 지금 재생 중인 소스와 음질, 소스 선택기, 선택 이유를 확인
- `0.7.12`: Spotify가 켜진 상태에서 업데이트할 때 설치가 실패하던 문제 수정
- `0.7.11`: Spotify의 「로그인 후 자동 실행」이 켜져 있으면 Windows 시작 때도 한글 가사로 열림(바로가기로 한 번 실행한 뒤부터)
- `0.7.11`: ivLyrics 7.0.18 적용. 이 설치본을 바꿀 수 없는 ivLyrics 자체 업데이트 알림은 더 이상 표시하지 않음
- `0.7.10`: 한국어가 아닌 Windows의 언어 환경에서 설치가 실패하던 문제 수정
- `0.7.8`: Windows 사용자 이름이 긴 PC 등에서 설치가 「설치에 실패했습니다」로 끝나던 문제 수정
- `0.7.8`: 한국어가 아닌 Windows에서 설치 · 업데이트 창을 영어로 표시하고, 쓸 수 없는 설치 폴더는 고를 때 바로 안내(`0.7.7` 시험판 내용 포함)
- `0.7.6`: 자동 업데이트 안정성 개선. 배포 저장소 주소가 바뀌어도 새 버전을 계속 찾음
- `0.7.5`: YouTube 음원이 Spotify 곡보다 크게 들리던 문제 수정. YouTube 플레이어와 같은 음량 보정을 음원 모드에도 적용
- `0.7.5`: 같은 볼륨 슬라이더 위치에서 YouTube 음원과 영상이 Spotify 곡과 비슷한 크기로 들리도록 볼륨 곡선을 맞춤
- `0.7.5`: Spotify 곡과 YouTube 곡이 볼륨 값을 함께 씀. YouTube 곡에서 바꾼 볼륨이 다음 Spotify 곡에도 그대로 적용
- `0.7.4`: 새 버전이 있으면 업데이트할지 묻고, 진행률을 보여 주며 내려받아 설치한 뒤 다시 실행
- `0.7.4`: Spotify 오른쪽 위 프로필 메뉴에서 설치 버전 확인과 수동 업데이트 확인
- `0.7.4`: 「데스크탑 오버레이 사용」이 켜져 있으면 가사 화면이나 YouTube 곡의 「가사 열기」를 누를 때 설치된 가사창을 자동 실행
- `0.7.3`: 바로가기를 두 번 누르거나 설치 직후 동시에 실행해도 도우미 오류 없이 시작
- `0.7.3`: 실행할 때 PowerShell 창이 뜨지 않고, Spotify가 더 빨리 열림
- `0.7.3`: AdGuard 등 네트워크 필터가 켜진 PC에서 "Failed to fetch"와 YouTube 모듈 로드 실패 수정
- `0.7.3`: 영상 ID에 "ad"가 들어간 YouTube 곡의 썸네일이 비던 문제 수정
- `0.7.2`: YouTube 음원 첫 재생 실패 수정(새 음원 주소가 재생 가능해질 때까지 대기, 실패 시 한 번 자동 재시도)
- `0.7.2`: 자동 발음을 한음 · 나무위키 표기 관례(장음 생략, 촉음 받침 ㅅ)에 맞춤

</details>

## 개발

<details>
<summary><strong>테스트 · 빌드 · 프로젝트 구조</strong></summary>

Python과 Node.js가 필요합니다.

```powershell
python -m pip install --target vendor -r requirements.txt
python -m unittest discover -s . -p "test_*.py"
node --test (Get-ChildItem test_*.cjs).Name
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/test_installer.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/test_bootstrap.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/test_auto_update.ps1
```

`0.7.2`부터 설치본은 데스크톱 오버레이를 포함하지 않아 저장소와 공개 다운로드만으로 빌드할 수 있습니다. 빌드는 `work/` 아래 새 후보 폴더에 만듭니다.

```powershell
python scripts/build_spotx_adapter.py
python scripts/fetch_distribution_inputs.py
npm ci --ignore-scripts --prefix tests/ui
python scripts/check_compatibility.py
python scripts/prepare_release.py --output-dir work/release-candidates/candidate-1
python scripts/build_installer.py --output-dir work/release-candidates/candidate-1
```

| 경로 | 역할 |
|---|---|
| `bridge.py` | 로컬 도우미 (발음 자료 조회, 원문 대조) |
| `phonetics.py` | 자동 발음 변환 |
| `hangul-lyrics.js` | Spicetify 확장 |
| `start.ps1`, `stop.ps1` | 실행 / 중지 |
| `installer/` | NSIS 설치 프로그램 |
| `scripts/` | 배포, 빌드 스크립트 |
| `overlay/` | 제품에 포함하지 않는 독립 WPF 시제품 소스 |

배포 절차는 [docs/RELEASE.md](docs/RELEASE.md), 구성 요소 버전 · 해시(`components.json`) 및 ivLyrics 유지 관리 절차는 [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md)를 참고하세요.

</details>

## 면책

- 개인이 취미로 만든 비공식 프로젝트이며, 있는 그대로 제공하고 어떤 보증도 하지 않습니다. 유지보수, 업데이트, 문의 답변은 시간이 날 때 하며 예고 없이 멈출 수 있습니다. Spotify가 바뀌면 일부 기능이 언제든 동작하지 않을 수 있습니다.
- 이 프로젝트는 Spotify AB와 관련이 없으며 Spotify의 승인이나 보증을 받지 않았습니다. Spotify는 Spotify AB의 상표입니다.
- 설치본은 공식 Spotify 클라이언트에 SpotX 패치를 적용하고 자동 업데이트를 막습니다. 클라이언트 수정과 광고 차단은 [Spotify 이용 약관](https://www.spotify.com/kr-ko/legal/end-user-agreement/)에 어긋날 수 있으며 Spotify가 계정을 제한할 수 있습니다. 사용에 따른 책임은 사용자에게 있습니다.
- 가사와 한글 발음 자료의 권리는 각 권리자에게 있습니다. 이 프로젝트는 가사를 배포하지 않고 사용자의 PC에서만 조회하고 저장합니다.
- YouTube 재생에는 YouTube 이용 약관이 적용됩니다.
- 권리자가 요청하면 해당 부분을 내립니다. [이슈](https://github.com/ForUltraplayer/SPOTIFY_PC/issues)로 연락해 주세요.

## 출처 및 라이선스

[SpotX](https://github.com/SpotX-Official/SpotX), [Spicetify](https://github.com/spicetify/cli), [ivLyrics](https://github.com/ivLis-Studio/ivLyrics)를 기반으로 하며 본 프로젝트의 독자 소스는 [GPL-3.0-or-later](LICENSE)로 배포합니다. 포함된 외부 구성 요소의 고지는 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)를 참고하세요. 가사 자체의 재배포 권한은 포함되지 않습니다.

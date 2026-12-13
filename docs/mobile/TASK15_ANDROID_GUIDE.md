# TASK-15 Android 개발·연결 가이드

이 패키지는 격리 개발용이다. 실제 학생 정보, 실서비스 운영, 미검수 교육 및 긴급 지침의 공개를 금지한다. 모든 기존 서버 공개 플래그는 유지한다. 화면은 서버의 응답을 표시하며 빈 데이터를 임의로 채우지 않는다.

## 준비 및 실행
- JDK 17, Gradle 8.9, Android SDK Platform 35 및 Android Studio. 기존 Gradle wrapper 바이너리는 제공되지 않는다. Android 8.0(API 26) 이상을 대상으로 작성했지만 기기 호환성은 미검증이다.
- 서버는 기존 TASK-14 개발 환경 가이드를 따라 격리 DB/Redis 및 승인된 시험 계정만 사용한다. `py -3.12 scripts/init_env.py`, `docker compose -f docker-compose.yml -f docker-compose.admin.yml --profile workers up -d --build`.
- 기본 앱 주소는 Android 에뮬레이터 전용 `http://10.0.2.2:8000/api/v1/`이다. 별도 개발 서버는 유효한 TLS 인증서가 있는 HTTPS 주소만 `-PskyDebugBaseUrl=https://<개발도메인>/api/v1/`로 지정한다. 실제 도메인으로 교체할 것. Android 실기기에서 10.0.2.2는 개발 PC 주소가 아니다. 실제 학생 데이터는 HTTP 테스트 환경에 입력하지 않는다.
- PowerShell: `cd android; gradle --no-daemon assembleDebug` (또는 프로젝트 루트에서 `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_android.ps1`). Linux: `bash scripts/build_android.sh`.
- 성공 시에만 `android/app/build/outputs/apk/debug/app-debug.apk`가 만들어진다. 현재 ZIP에는 APK가 없다. Release 빌드는 명시적으로 비활성화했다.
- 서명된 오프라인 지침의 공개키·키 ID는 TASK-13 가이드에 따라 빌드 속성으로 전달한다. 실제 승인 지침 및 키는 포함하지 않았다. 서명 개인키는 앱이나 일반 API 서버에 배치하지 않는다.

## 선택형 Kakao 지도
기본 빌드에서는 외부 지도 앱으로 공개 시설 좌표만 연결하고 내장 지도는 이용 불가 상태를 표시한다. Kakao Maps Android v2 의존성 및 선택 소스는 이용조건과 SDK 인증을 별도로 확인한 개발 환경에서만 사용한다. `-PskyKakaoMapApproved=true -PskyKakaoNativeKey=<발급된_네이티브_앱_키>` 옵션을 적용한다. 개발 패키지 `kr.skylibrary.app.dev` 및 실제 서명 키 해시를 등록해야 한다. Native key는 앱 식별용이며 서버용 REST/관리자 키를 앱에 입력하지 않는다. 실제 SDK 버전 해석·컴파일·표시는 미검증이다. 지도에서 사용자 정밀 위치를 표시하거나 SDK로 전송하는 기능은 없다. 공개 시설 좌표의 SDK 전송은 사용자 탭 이후에만 시도한다. 실제 도보 경로는 미구현이며 외부 지도 앱으로 연결한다.

참고 공식 문서: https://apis.map.kakao.com/android_v2/docs/getting-started/quickstart/ ; https://apis.map.kakao.com/android_v2/docs/api-guide/label/label/ ; https://developer.android.com/jetpack/androidx/releases/media3 ; https://developer.android.com/reference/android/location/LocationManager . 공식 문서에 따라 작성한 코드이며 설치/승인/빌드 성공의 증거가 아니다.

## 기능 사용 및 제한
- 로그인/이메일 인증/MFA는 기존 TASK-07 시험 계정만 허용된다. 계정 정책과 서버 허용 목록을 먼저 설정한다. 정책 동의 UI는 서버 정책을 읽어 모든 표시 항목을 동의하는 구현이므로 개발 정책 목록과 필수 정책 설정이 일치해야 한다. 토큰은 Android Keystore AES-GCM으로 보호하며 갱신 요청은 직렬화한다. 탈퇴 접수증은 실행 중 메모리에서만 유지하며 완전 파기 기능이 아니다.
- 학년/분류/영상/퀴즈/모의훈련/기록은 승인된 서버 버전만 사용한다. MP4/HLS는 Media3 코드 경로를 사용한다. 공식 임베드/외부 링크는 브라우저로만 연결하고 완료 진도를 인정하지 않는다. 인앱 임베드, 재생 검증, 강제 종료 직전 저장 보장, 개인 기록의 영구 오프라인 동기화는 미완료다. 실제 시청 여부를 증명하지 않는다.
- 긴급 도움 버튼은 모든 주 화면에 고정하고 기존 TASK-13의 오프라인 화면, 서명 검증, Room 및 WorkManager를 보존한다. 온라인 응답은 승인된 지침 모드 및 출처 존재가 필요하며 15초 표시 제한을 둔다. 실제 승인 콘텐츠가 없는 초기 상태는 기본 도움 안내만 표시한다. 전화 연결은 이용자 탭 ACTION_DIAL, 통신 상태에 따름.
- 시작 대기질 팝업은 지역 선택 전 조회 불가를 명시한다. 수동 지역 선택 후 다시 열면 API 조회가 가능하다. 지역은 앱 ViewModel 세션에서만 유지하며 위치 수집을 자동 시작하지 않는다. 주변 시설 조회는 별도 동의 및 OS 권한 후 Android 11 이상에서 일회성 위치를 이용한다. 더 낮은 OS 또는 거부/실패 시 수동 지역을 사용한다. 정밀 위치를 기록·캐시·AI 전달하지 않는다. 좌표 기반 데이터 수신과 지도 표시는 실검증 전이다.
- 관리자 UI는 내부 개발용 계약 기반 JSON 편집 화면이다. 실제 서버 RBAC/MFA 및 승인 분리 정책을 우회하지 않는다. 파일 업로드·전문가 증빙·개인키 서명은 기존 격리 CLI 절차를 유지한다. 모든 관리자 기능의 전용 사용자 친화적 폼과 실제 작업 완료 검증은 아직 필요하다.
- 앱 설정은 기본 비공개, 버전 API는 미승인 404, 콘텐츠 오류 신고는 승인 버전의 사유 코드만 허용하고 원문 및 사용자 ID 미저장. API 등록 129/135이며 배포 버전 등록, 개인정보 export 3개, 알림 2개는 미등록. 앱 버전 조회도 실제 공개 버전 DB 조회는 미구현이다.

## 검증 절차
프로젝트 루트에서 `python -m pytest -q backend/tests`, `python -m scripts.validate_api_contract`, `python -m scripts.verify_task15_jvm`, `python -m scripts.check_task15_syntax`, `python -m scripts.verify_task13_jvm`. 앞의 테스트는 합성/SQLite 기반이며 JVM 검사는 Android 런타임 검증이 아니다. Android SDK 환경에서 `assembleDebug`부터 실행하고 실제 Galaxy에서 TalkBack/글자 확대/화면 회전/권한 거부/오프라인/토큰 회전/실제 MP4 및 HLS/긴급 도움/서명 번들/지도 표시를 별도로 시험해야 한다. 공개 조건 검토 및 전문가 검수 전 운영 배포 금지.

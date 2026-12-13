# 개발·비공개 스테이징 설치 및 운영 가이드

현재는 APK가 없어 학생용 설치가 불가능하다. 아래는 승인된 성인/합성 계정만 쓰는 비공개 개발 절차이며 Release 빌드나 실제 공개 절차를 활성화하지 않는다. 중앙 HTTPS 서버가 실제 준비된 뒤에만 APK에 해당 URL을 고정한다. 일반 사용자는 최종 승인된 APK만 설치하고 별도 Python/Docker/Ollama, 수동 IP, 같은 Wi-Fi, USB가 필요 없는 구조를 목표로 한다.

## 1. 선행 환경
- 별도 Python 3.12 가상환경, Ubuntu 서버와 Docker Compose, JDK 17, Gradle 8.9, Android SDK platform 35 및 build-tools 35.0.0, ADB. Android Studio SDK Manager와 공식 Gradle 배포를 이용. SDK/Gradle 체크섬 및 서명은 공식 배포 기록에서 대조한다. 본 ZIP에 도구나 키는 포함하지 않는다.
- 실제 도메인 및 신뢰된 TLS 인증서, 허용된 테스터 IP/VPN 및 관리자 IP, 비밀 설정은 저장소 밖. 인증서 오류 우회 금지. 실제 키와 학생 개인정보를 Git/ZIP/로그에 넣지 않는다.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
python -m pip check
python -m pytest -q backend/tests
python -m scripts.validate_api_contract
python -m scripts.task19_preflight --inventory-only
```
기본 preflight는 NO_GO로 exit 2. `--inventory-only`는 정보 확인만 성공으로 반환한다. 이 명령은 서버 접속, 실환경 검증 또는 승인과 무관하다. 후보 의존성이 설치되지 않으면 중단하고 실제 설치 가능한 보안판을 확인한 뒤 호환 테스트를 반복한다.

## 2. 서버
`docs/deployment/TASK16_DEPLOY_GUIDE.md`, `docs/integration/TASK17_RUN_GUIDE.md`, `docs/testing/TASK18_TEST_GUIDE.md`의 **비공개 스테이징** 절차를 사용한다. 현재 스키마 head는 0006_privacy_runtime 및 88 테이블이다(이전 가이드의 0005 설명은 역사 기록). 신규 일회용 DB에서만 통합/경쟁 검사를 수행한다.

```bash
infrastructure/staging/stage.sh config --quiet
infrastructure/staging/stage.sh up -d --build --wait --wait-timeout 240
infrastructure/staging/verify_db.sh
infrastructure/staging/stage.sh exec -T api python -m scripts.verify_task17_pg --disposable
infrastructure/staging/stage.sh exec -T api python -m scripts.verify_task18_pg_refresh --disposable
```
검사 스크립트의 일회용 DB 및 합성 계정 설정 조건을 먼저 확인한다. 실제 Redis/Ollama/provider/SMTP는 TASK-11/12 가이드의 probe 명령으로 승인된 환경에서만 검증한다. 실제 DB 백업 복원은 별도 복구 호스트/DB로 수행하고 운영 데이터를 직접 덮어쓰지 않는다. `verify_task16_backup`은 합성 파일 시험에 한정된다.

## 3. 보안 및 공급망
현재 설치 패키지 목록 `logs/local_python_inventory.json`은 이 환경의 Python 패키지 인벤토리이며 컨테이너 SBOM이 아니다. 신뢰된 도구를 별도 설치한 후 실제 빌드 이미지별 immutable digest를 확인하고 Syft/Trivy를 사용한다. 다음은 재현 명령 예시(미실행)이며 스캔 DB 최신성 및 예외 승인도 기록한다.

```bash
python -m pip_audit -r backend/requirements-dev.txt
bandit -r backend/app -f json -o bandit-results.json
# 실제 이미지 digest를 운영자가 확인한 후 IMAGE에 설정
syft "$IMAGE" -o cyclonedx-json > image-sbom.json
trivy image --exit-code 1 --severity HIGH,CRITICAL "$IMAGE"
```
의존성·컨테이너·Android 라이브러리 및 실제 배포 빌드에 대한 SBOM/CVE/침투 검사, DB 권한, 운영 부하, 복원 훈련을 별도로 완료해야 한다. 설치 버전 일치만으로 보안 승인하지 않는다.

## 4. Android 비공개 Debug 빌드 및 실기기 시험
```bash
java -version
gradle --version
sdkmanager 'platforms;android-35' 'build-tools;35.0.0'
cd android
# DOMAIN은 실제 검증된 스테이징 도메인 값
# 접근 IP/VPN 및 TLS 준비 후
 gradle --no-daemon assembleDebug "-PskyDebugBaseUrl=https://$DOMAIN/api/v1/"
```
빌드 성공 시에만 `android/app/build/outputs/apk/debug/app-debug.apk` 존재를 확인한다. 패키지 `kr.skylibrary.app.dev`는 개발 전용. 실제 파일을 `apksigner verify --verbose --print-certs`, `aapt2 dump badging`, `sha256sum`으로 점검한다. 승인된 테스트 갤럭시에만 설치하고 Wi-Fi/LTE/5G 각각에서 HTTPS·앱 기능·접근성·오프라인·전화 다이얼 화면(실제 긴급기관 전화 발신 금지)을 확인한다. 실제 `adb install`은 개발 테스트이며 최종 사용자 요구 조건이 아니다. 동의 없는 위치 사용 및 실제 학생 데이터 금지. 상세 지침 없이 기본 도움 경로 유지.

## 5. 릴리스 후보 검사(현 패키지로 Release를 빌드할 수 없음)
나중에 독립 승인된 별도 릴리스 환경에서 실제 파일을 확보한 경우에만 읽기 전용 검증을 사용한다. 해시·인증서 지문·버전은 독립적으로 확인한 승인 기록에서 가져온다. 이 도구는 서명이나 배포를 하지 않으며 검사 성공도 GO가 아니다.

```bash
python -m scripts.verify_task19_apk "$APK" --sha256 "$APPROVED_SHA256" --certificate-sha256 "$APPROVED_CERT_SHA256" --version-code "$APPROVED_VERSION_CODE" --version-name "$APPROVED_VERSION_NAME"
```
검증 대상은 `kr.skylibrary.app`, non-debuggable, v2/v3, 단일 예상 서명자, 정확한 버전/해시, CALL_PHONE 권한 없음. 신뢰된 도구와 불변 파일을 사용한다. 실제 배포 호스트의 파일과 HTTPS 다운로드 해시 대조, 업데이트 및 철회/롤백은 별도 실환경 검증 대상이다. 최신 승인 버전 회수 시 자동으로 과거 APK를 제공하지 않는다. 이미 설치된 기기나 다운로드된 파일의 즉각 회수는 보장하지 않는다.

## 6. 배포 금지
`RELEASE_GATE_TASK19.md`의 차단 항목을 해결하기 전 운영 공개 플래그 및 Release variant를 해제하지 않는다. 본 ZIP에 실제 APK, 도메인, 인증키, 전문가 승인, 운영 서명키는 없다. 코드 자체도 아직 미완성인 기능이 있으므로 검수만 남았다고 판단하지 않는다.

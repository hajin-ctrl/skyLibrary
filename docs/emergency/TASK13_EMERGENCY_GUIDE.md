# TASK-13 개발용 긴급 대응 및 오프라인 지침 가이드

## 기본 상태
- 이 프로젝트는 개발용이다. 실제 학생 이용, 승인 없는 긴급 지침 제공 및 운영 공개 금지. `ENABLE_EMERGENCY_TEST=false`, 계정/AI/콘텐츠 공개 플래그 false 유지. 키·원본·권리 증빙·실제 승인본은 제공되지 않는다.
- 119/112 ACTION_DIAL 및 주변 성인 도움 UI는 앱 시작 화면에 배치. 전화 앱이 없거나 통신망이 없는 경우 실제 통화 성공을 보장하지 않는다. `CALL_PHONE`, GPS 권한을 추가하지 않았다. APK/Android 실기기 실행 미검증.
- 기본 REST: GET `/api/v1/emergency/scenarios` → 빈 목록, 상세 GET → 404, GET `/api/v1/emergency/offline-version` → manifest null, GET `/api/v1/emergency/offline-bundle` → 404, POST analyze/respond → 고정 fallback. DB/AI/Redis 장애에서도 fallback이 유지되나 실제 최악 응답 지연 미측정. Android 기본 UI는 서버 응답을 기다리지 않는다.

## 서버 개발 환경
```powershell
py -3.12 scripts/init_env.py
docker compose up -d --build
docker compose exec -T api python -m scripts.task13_emergency status
```
DB는 기존 85개 테이블, Alembic `0004_learning_runtime` head를 사용한다. `offline_bundles`와 `offline_bundle_members`에 서명·회원 데이터가 아닌 프로토콜 버전만 기록한다. PostgreSQL 실행 미검증. Nginx 개발 allowlist에 guest 긴급·수동 지역·AED·대피·재난 경로를 추가했다. 기존 127.0.0.1 바인딩을 유지한다. 실제 Docker/Nginx config 검증은 미수행. 관리자·인증·ready 등은 이 ingress에서 열지 않는다.

## 검수 승인 및 번들 발급 (전문가/원본 확보 후만)
1. TASK-14에서 신규 공식 원본, 이용조건(온라인 안내와 오프라인 배포 모두), 출처·페이지, 전문가 자격 증빙, 독립 검수, 승인/회수 시스템을 확보한다. 이 단계에서 `review_note` JSON의 구조만 검사한다. 증빙 진위나 전문성 자체는 코드가 인증하지 않는다. `REVIEW_ATTESTATION_TEMPLATE.json`의 빈 값 및 UNKNOWN은 의도적으로 실패한다. 실제 지침이나 검수를 임의로 작성하지 말 것.
2. `load_protocol`이 사용하는 canonical payload와 동일하게 TASK-14 publisher에서 seal을 생성한다. TASK-13에서 title, scenario_code까지 해시 범위에 추가. 본문/질문/선택지/분기/금지 행동/출처 및 required_facts가 포함된다. 기존 TASK-04 EmergencyDraft.required_facts는 list, DB runtime alias는 JSON object `scenario_aliases`를 읽는다. TASK-14에서 호환 가능한 매핑/계약을 확정할 필요가 있다. 콘텐츠 변경은 새 버전을 생성하며 승인·회수 시 같은 버전/공개 행 잠금 규칙 사용. DB 락 및 동시성은 아직 검증하지 않았다.
3. 검수자가 작성자와 다른지, 검수 최신성, reviewed_hash==body_hash, sealed, 공식 URL, 원본 출처 verified, 자료 위치/권리 근거 및 만료 시각을 재검증한다. 상세 지침은 0건이면 제공하지 않는다. 프로토콜은 순환·도달 불가·누락 분기·모름 선택지 누락·초과 길이 등을 거부한다.
4. 실제 테스트용 별도 키(운영키 아님) 생성: `python -m scripts.task13_emergency keygen C:\private\task13-signing.pem`. 프로젝트 외부 경로에 암호화 PEM을 생성하고 공개키 DER Base64만 출력한다. 패스프레이즈는 직접 입력. Windows 파일 ACL은 운영자가 제한해야 한다. 개인키는 API/Worker, Git, APK, .env에 넣지 않는다. 개인키 파일을 열 수 있는 신뢰된 오프라인 운영 환경에서만 발급을 실행한다.
5. `.env`에 `EMERGENCY_SIGNING_KEY_ID` 및 출력된 `EMERGENCY_PUBLIC_KEY_B64`를 넣는다. `ENABLE_EMERGENCY_TEST=true`는 격리된 개발 환경에서 실제 권리·승인 검토 후에만 사용한다. 서명 발급은 DB에 접근 가능한 신뢰된 별도 프로세스에서 `python -m scripts.task13_emergency issue --key <프로젝트 밖 암호화 PEM> --version <승인 버전 UUID> --hours 6 --apply`로 한다. Docker DB는 내부망에 있으므로 호스트 CLI에서 연결할 수 있는 일회성 보안 연결을 별도 준비해야 한다. API 컨테이너에 개인키를 상시 마운트하지 않는다. 발급 CLI는 0건 또는 미승인, 만료, 키 불일치시 실패한다. DB 실행/발급 성공은 미검증.
6. `python -m scripts.task13_emergency revoke <bundle_no> --apply`는 로컬 신뢰 운영자 전용. 관리자 RBAC/MFA·감사·승인 API 발급/회수는 TASK-14 연계. 최신 번들 실패 시 과거 번들로 자동 복귀하지 않는다. 매 응답 때 DB 멤버를 재구성해 원문 해시·서명·승인 및 만료를 검증한다. 콘텐츠 회수 직후 새 조회에서 차단하되 동시 회수와 발행/응답 경합은 실제 PostgreSQL 시험 필요.

## 서명 계약
- ECDSA P-256 SHA-256, DER signature를 표준 Base64로 반환. 공개키는 X.509 SubjectPublicKeyInfo DER Base64. 고정 문자열 `SKYLIBRARY-OFFLINE-V1` 뒤에 bundle_id, bundle_no, schema_version, min_app_version, content_hash(소문자 SHA-256 hex), signing_key_id, issued_at UTC epoch seconds, expires_at UTC epoch seconds를 순서대로 LF 분리하고 마지막 LF 추가. 서명 자체는 메시지에서 제외.
- payload는 정확한 UTF-8 JSON bytes, SHA-256 및 signature 검증 이후만 JSON parse. 최대 512,000 bytes/20개 프로토콜. 초기 6시간, 최대 24시간, 멤버 공개 만료보다 늦지 않게 설정. 앱 최소 versionCode=13. 승인 없이 내장된 상세 지침은 없음. 서명키 교체/폐기는 새 APK pin 배포 및 번들 회수 절차 필요(미구현). 서버의 DB 백업 복원 시 generation 복원 방지 운영 절차 필요.
- APK 빌드 시 `android` 디렉터리에서 `gradle assembleDebug -PemergencySigningKeyId=<공개키 ID> -PemergencyPublicKeyB64=<DER Base64>` (Gradle 8.9, JDK17, SDK35 필요). 값 미설정 시 상세 번들을 수용하지 않는다. 공개키 ID/키는 서버와 동일해야 한다. 기존 Release variant 차단 유지. 기본 debug 연결은 에뮬레이터 10.0.2.2 HTTP만 허용한다. 실제 학생이나 실제 승인 콘텐츠 전송은 금지, 운영 HTTPS 및 신뢰 기반 회수 검증은 이후 단계. APK 빌드 성공은 이번에 확인하지 못했다.

## 오프라인 Android
- Room 단일 행에 공개 지침과 manifest, 최고 수용 번호, 회수 번호 하한, 마지막 시각 및 monotonic clock 기준 저장. 사용자 응답은 화면 메모리에만 둔다. 재기동·정정 시 질문 상태 초기화. WorkManager unique periodic(최소 15분, 정확한 시각 보장 아님), 시작/수동 one-time refresh, 동시 작업 Mutex, 갱신 후 서버 버전 재확인. 네트워크 오류 때 유효한 기존 번들만 유지, 명시적 미공개/회수/서명 오류에는 상세 표시 제거.
- 같은 부팅 세션에서 wall + elapsedRealtime 및 boot count로 만료 확인. 재부팅 또는 신뢰할 수 없는 시간에는 온라인 갱신 전 상세 지침 숨김. 119/112 및 성인 도움은 항상 남는다. 오프라인 회수는 즉시 전파되지 않는다. 루팅/앱 데이터 삭제/재설치/DB 복원에 대한 절대적 롤백 방지는 아니다. 로컬 backup 비활성, 신뢰 키·운영 TLS·복원/키 교체 정책 필요.
- 앱 화면은 고정 신고/도움 먼저, 승인된 번들만 선택 및 규칙 기반 질문. 온라인 analyze/respond REST는 서버에 존재하며, Android에서는 온라인 자연어 대화 UI가 아닌 서명 번들 갱신 + 로컬 분기 방식으로 구현했다. 향후 TASK-15에서 UI 및 API 통합 확장. 상세 GET은 승인 메타데이터와 고정 entry fallback을 반환하며 실제 세션은 analyze에서 시작한다.
- 지역명 수동 검색 및 시설/재난 조회를 TASK-12 계약으로 연결. 시설 좌표만 geo: 외부 지도 앱으로 사용자 탭 시 전달. GPS/지도 SDK/도보 길찾기/실제 공공데이터는 미검증 또는 후속. 상태 fresh/stale/unavailable, 갱신 시각, 제공 출처를 표시. 조회 실패 또는 빈 자료가 안전을 보장하지 않음. 원본 위치와 긴급 대화 영구 저장 금지.

## 검증 실행
```powershell
python -m pytest -q backend/tests
python -m scripts.validate_api_contract
python -m scripts.verify_task13_jvm
```
마지막 명령은 `kotlinc` 및 `java`가 필요하다. Python 생성 ECDSA 서명을 순수 Kotlin/JVM 코드로 검증하고 합성 질문 분기를 검사한다. Android Gradle, JSON parser, Room, WorkManager, Intent의 실기기 통합검사는 아니다. 실제 임상·재난 행동 평가와 전문가 검수는 미수행. 실기기에서 첫 화면, 전화 앱 없는 경우, 네트워크/DB/AI 장애, 재부팅/시간 변경, 동시 탭, 변조/만료/회수, 화면 회전, TalkBack, 실제 provider 상태 등을 별도로 검증한다. 실제 신고 번호로 테스트 전화를 걸지 않는다.

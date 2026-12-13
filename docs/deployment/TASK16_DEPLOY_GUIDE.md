# TASK-16 중앙 서버: 비공개 스테이징 배포 가이드

## 범위 및 절대 제한
이 패키지는 **개발/스테이징 구성 코드**이며 실제 원격 Ubuntu 호스트가 개통된 것은 아니다. `APP_ENV=development`와 공개 플래그 false를 유지한다. Release Android variant도 비활성 상태다. 실제 학생 개인정보, 미검수 지침, 임의 API 키/URL/모델 digest를 사용하지 않는다. 최종 구조는 인터넷 HTTPS 중앙 서버 + APK(빌드 때 URL 고정)이며, 운영자가 서버를 운영하고 사용자는 Python/Docker/모델/동일 Wi-Fi/수동 IP 설정을 하지 않는다. 지금의 스테이징은 허용된 테스트 IP/VPN에서만 접근한다. 공개 서비스 전환은 별도 법적·안전·보안 승인 후 TASK-17~19에서 구현해야 한다.

## 1. 호스트 및 환경 준비
- Ubuntu 24.04 LTS 권장(선택값), 운영자 SSH 키와 복구 콘솔, 별도 개발 호스트, 충분한 저장공간, NTP, 실제 DNS 도메인 및 신뢰된 TLS 인증서. Docker Engine 28 이상 및 Compose v2, host nginx, Python 3.12, curl, OpenSSL, GPG, tar. 실제 사양·가격·호스트는 정해지지 않았다. CPU/RAM/GPU/모델 속도와 동시 사용자 목표는 실측 필요.
- NVIDIA GPU는 드라이버와 NVIDIA Container Toolkit의 실제 검증 후 `SKY_STAGE_GPU=1`로 선택. CPU 모드 지원 여부/응답시간도 실측 대상. 이 단계는 모델 다운로드를 수행하지 않는다.
- 공식 설치 문서 https://docs.docker.com/engine/install/ubuntu/ 를 사용한다. Docker 네트워크/방화벽 https://docs.docker.com/engine/network/packet-filtering-firewalls/ 및 https://docs.docker.com/engine/network/port-publishing/ 확인. Docker의 게시 포트가 UFW 규칙을 우회할 수 있으므로 DB/Redis/Ollama 포트를 게시하지 않는다. 내부 네트워크에서 API의 loopback publish 동작은 실Docker 검증 필요.
- 이미지 tag는 기존 프로젝트와 호환을 위한 후보(POSTGRES 16 pgvector, Redis 7.4, Ollama latest)이지 최신 보안판 확정/불변 lock이 아니다. 운영자가 실제 이미지를 검증하고 `compose.env`의 `*_IMAGE`를 실제 digest 고정값으로 교체한다. Python/Android 의존성 lock과 취약점 검사는 TASK-17/18에서 보완한다.

## 2. 분리된 스테이징 설정 생성
소스 루트에서 실행. 아래 경로는 운영자가 선택하는 예시이며 실제 서버 주소가 아니다. Docker 권한은 호스트 root 수준이므로 전용 관리 계정에서만 실행.

```bash
export SKY_STAGE_DIR=/srv/skylibrary-stage-private
sudo python3 scripts/task16_stage.py init "$SKY_STAGE_DIR" --release task16-dev1
# 운영자만 설정 파일을 읽고 compose를 실행. 필요한 경우 운영 계정으로 디렉터리 소유권 변경.
sudo chown -R "$(id -u):$(id -g)" "$SKY_STAGE_DIR"
sudo chown -R 10001:10001 "$SKY_STAGE_DIR/raw" "$SKY_STAGE_DIR/processed"
# raw/processed는 컨테이너 appuser가 쓰도록 한다. 호스트 백업은 root/승인된 운영자로 실행.
infrastructure/staging/stage.sh config --quiet
infrastructure/staging/stage.sh up -d --build --wait --wait-timeout 240
infrastructure/staging/verify_db.sh
infrastructure/staging/monitor.sh
```

`stage.sh`는 기존 `docker-compose.yml`과 분리된 프로젝트를 사용한다. `bootstrap`(계정 및 vector 확장), `migrate`(0006_privacy_runtime), `grants`(권한 분리)는 순서대로 1회 실행된다. API는 postgres 소유자/부트스트랩 암호를 받지 않는다. `sky_api`는 기존 모놀리스 기능 때문에 업무 테이블 DML 권한이 넓고, `sky_ai`, `sky_content`, `sky_live`, `sky_scheduler`는 별도 로그인과 필요한 테이블 권한을 사용한다. 사용자 행 잠금으로 인해 AI·콘텐츠·스케줄러의 users SELECT(현재 ORM이 전체 행을 읽음)와 UPDATE(id) 권한이 필요하다. 필드 단위 최소권한·RLS·DB 운영 백업 전용 계정은 아직 미완성. 실제 `verify_db.sh`로 권한을 확인하고 전체 워커 흐름을 실DB에서 별도 테스트한다. 부트스트랩 역할은 기존 암호를 설정 파일 값으로 맞추므로 신규 전용 DB에만 적용; 다른 앱 DB에 실행하지 말 것.

비밀 파일은 소스 밖 0700 디렉터리, 환경 파일 0600. `redis.conf`는 컨테이너 읽기용 0644이되 부모 디렉터리가 0700이다. Redis 인증은 내부 공유 암호이며 persistent state/appendonly 꺼짐. Docker 관리자에게 env가 보일 수 있어 완전한 secrets vault는 아니다. 키를 로그·Git·APK에 넣지 않는다. API, AI 및 콘텐츠 역할은 인증/상태 호환을 위해 JWT·암호화 키 일부를 공유한다. 인증용 key rotation/secret vault/Redis ACL 분리는 후속 작업. PostgreSQL은 SCRAM, API 컨테이너 read-only rootfs/tmpfs, restart unless-stopped. Docker logs는 10MB×3 제한, API access log 비활성. 장애가 healthcheck만 실패하는 경우 Docker restart policy가 자동 복구하지 않을 수 있으므로 운영자 알림 및 수동 조치 필요.

## 3. 신뢰된 HTTPS ingress
실제 DNS 및 인증서는 운영자 제공. ACME DNS-01 또는 승인 CA로 인증서를 발급(실제 인증서 발급, DNS, 자동 갱신은 수행하지 않았다). 인증서 fullchain과 private key의 파일 권한/만료 확인. nginx TLS 안내 https://nginx.org/en/docs/http/configuring_https_servers.html . `--bind`에는 실제 서버 인터페이스 IP(또는 VPN IP), `--tester`에는 허용 테스트 원본 CIDR, `--admin`에는 별도 관리자 원본 CIDR을 넣는다. public /0 금지. 아래 변수는 직접 검증된 값으로 설정해야 한다.

```bash
# DOMAIN, BIND_IP, FULLCHAIN, TLS_KEY, TESTER_CIDR, ADMIN_CIDR 환경값을 먼저 지정
sudo python3 scripts/task16_stage.py nginx --domain "$DOMAIN" --bind "$BIND_IP" \
  --cert "$FULLCHAIN" --key "$TLS_KEY" --tester "$TESTER_CIDR" --admin "$ADMIN_CIDR" \
  --port 18000 --output /etc/nginx/conf.d/skylibrary-stage.conf
sudo nginx -t
sudo systemctl reload nginx
```

같은 bind:443의 default server 충돌이 없는지 확인. 실제 CA 체인·호스트명 일치·TLS 1.2/1.3·갱신 후 nginx reload 검증. HTTP 80 공개하지 않으며 스테이징 도메인은 허용된 tester에게만 443 허용. `/admin/*`, `/ready`는 별도 admin IP 허용. API 자체 RBAC·MFA도 계속 적용. Nginx에 신뢰되지 않은 reverse proxy/CDN을 추가하지 말고, 원본 IP 확인 방법을 별도 설계. `infrastructure/staging/firewall.md` 참조. 실제 방화벽 및 외부 네트워크 접속 검사는 미수행. TLS 루프백 시험은 임시 자체 서명 인증서로만 했다. 앱은 자체서명 인증서 신뢰 우회 금지.

## 4. AI, scheduler, 공공데이터, SMTP
모델 사용 시 실제 서비스 설치 및 digest 설정 필요:

```bash
infrastructure/staging/stage.sh --profile ai up -d ollama
infrastructure/staging/stage.sh exec -T ollama ollama pull qwen2.5:7b
infrastructure/staging/stage.sh exec -T ollama ollama pull bge-m3
infrastructure/staging/stage.sh exec -T ollama ollama list
# 전체 SHA256 digest 조회(임의 값 금지)
infrastructure/staging/stage.sh exec -T api python -c 'import httpx; print([(m["name"],m["digest"]) for m in httpx.get("http://ollama:11434/api/tags",timeout=10).json()["models"]])'
# features.env에 실제 AI_LLM_DIGEST, RAG_EMBEDDING_DIGEST 설정 후
infrastructure/staging/stage.sh --profile ai --profile workers --profile live up -d --build --force-recreate
infrastructure/staging/stage.sh exec -T api python -m scripts.task11_agent probe-state
infrastructure/staging/stage.sh exec -T api python -m scripts.task11_agent probe-model
infrastructure/staging/stage.sh exec -T api python -m scripts.task10_rag probe-model
```

모든 공개 기능 false 유지. 필요한 경우에만 승인된 합성/성인 개발 테스트 계정의 allowlist 및 정책 ID와 각 `ENABLE_*_TEST`를 설정한다. 공공데이터 키는 `live.env`(외부 갱신), API의 카카오 서버키와 SMTP는 `api.env`에만 입력. mapping은 실제 해시와 검수 증빙 후 `mapping`에 저장, `features.env`의 `LIVE_MAPPING_PATH=/app/data/integrations/private/...` 설정. 기본 API에는 외부 egress가 없으며 SMTP/외부 geocoder는 제공기관 이용 조건·egress firewall 검토 후 `SKY_STAGE_API_EGRESS=1`으로 명시적 선택. 실제 이메일 검증은 허용된 테스트 계정만 `stage.sh exec -T api python -m scripts.task12_live probe-smtp --send`. `live-worker`/Ollama 다운로드 망의 인터넷 egress는 허용되므로 DNS/egress 정책을 별도 검토한다. Provider 갱신은 `stage.sh exec -T live-worker python -m scripts.task12_live refresh aed --apply` (실제 키 및 검수 전 금지). 스케줄러 1개, worker별 큐 분리. 카드뉴스 자동 승인 금지.

## 5. 감시 및 상태 확인
`monitor.sh`는 loopback health/ready, 서비스 상태, CPU·RAM·호스트 부하·디스크·GPU(가능한 경우)를 샘플링하며 비정상 health/ready에 exit 1. systemd timer/service 예시는 경로와 권한 검토 후 설치. 원격 통합 알림·Prometheus·SLO·GPU 부하/성능 검사는 아직 없다. Nginx 접속 로그와 앱 access log를 끄고 인증 오류·DB 쿼리의 민감정보 출력을 억제했지만 전체 third-party log의 비식별화 감사가 필요하다. `stage.sh ps -a`와 `verify_db.sh` 확인; 원시 컨테이너 로그 공유 전 민감정보 제거.

## 6. 백업 및 복구
공식 PostgreSQL 16 pg_dump/pg_restore: https://www.postgresql.org/docs/16/app-pgdump.html , https://www.postgresql.org/docs/16/app-pgrestore.html .
- 승인된 운영자만 접근 가능한 암호화 파일시스템의 백업 디렉터리, GPG 수신자 공개키 **전체 지문** 사전 확인. 개인키는 별도 안전한 복구 위치에 관리. DB 암호화 필드 복호화에 필요한 기존 인증 암호화 키, 서명 키/인증서, 설정 및 역할 정보는 별도 암호화 금고로 복구 계획에 포함한다(이 백업 파일에는 비밀키를 넣지 않는다). Redis는 임시 상태이며 백업하지 않는다. raw 원본 및 매핑만 보관; processed 파생물은 재생성 계획 필요.
- 유지보수 시간에 모든 API/worker/scheduler 및 CLI 작성자를 중지한 뒤 일관된 DB와 원본 파일을 백업. 스테이징 데이터만 사용. 원본 및 백업 내용은 실제 학생정보 사용 금지. 30일 보관은 기존 정책 초안이며 법적 요건에 맞춰 결정. 평문 임시파일은 작업 후 삭제하지만 SSD에서 완전 소거를 보장하지 않으므로 암호화 파일시스템 필수.

```bash
infrastructure/staging/stage.sh --profile ai --profile workers --profile live stop scheduler api ai-worker content-worker live-worker
# 실제 승인된 디렉터리, GPG 지문을 환경변수로 지정한 뒤 운영자 실행
export SKY_BACKUP_MAINTENANCE_ACK=STOPPED_WRITERS
infrastructure/staging/backup.sh
```

`backup.sh`는 실제 pg_dump -Fc, pg_restore 목록 검사, 원본·매핑 tar, SHA256, GPG 암호화 및 덮어쓰기 금지. 백업 종료 후 이전 사용 서비스만 명시적으로 재시작. 자동 정기 백업은 실제 운영 유지보수 시간에 예약해야 하며 이번에는 자동 중단 timer를 켜지 않는다.

복원은 별도의 신규 config dir, 다른 포트 및 `SKY_STAGE_PROJECT=skylibrary-stage-drill1` 등 새 프로젝트명에서만 수행. GPG 복호화 및 SHA256, 경로 탈출/링크 거부, 신규 비어 있는 DB 검사. 신뢰된 자체 백업만 복원한다. GPG recipient 암호화는 배포자 서명이 아니므로 원본 보관 위치·무결성을 별도 확인.

```bash
# 별도 환경을 init --release drill1 --port 18001 로 생성하고 SKY_STAGE_DIR 설정
export SKY_STAGE_PROJECT=skylibrary-stage-drill1
export SKY_RESTORE_ACK=NEW_ISOLATED_DATABASE
infrastructure/staging/restore_drill.sh "$ENCRYPTED_BACKUP"
sudo chown -R 10001:10001 "$SKY_STAGE_DIR/raw" "$SKY_STAGE_DIR/processed"
infrastructure/staging/verify_db.sh
```

실제 복원은 권한/키 복구/원본 해시/샘플 업무 흐름까지 검증해야 완료다. 이번에는 GPG 합성 archive 검증만 성공. 원본 DB를 삭제하거나 강제로 downgrade하지 않는다. 롤백은 기존 소스·이미지 digest 및 설정 버전 보관, 유지보수 후 새 프로젝트에 검증된 백업 복원, 이전 버전 호환 검사 후 host nginx upstream을 검증된 포트로 전환(nginx -t 후 reload). 기존 원격 운영 서버 롤백 미실행. 최초 staging과 공개 기능의 schema 호환성은 아직 미검증. 별도 staging CI workflow는 수동 실행이며 원격 실행 안 됨.

## 7. Android 연결
기존 TASK-15 Gradle 8.9, JDK17, SDK35 및 Android Studio 필요. 실제 신뢰된 HTTPS 주소 준비 이후 개발자 빌드:

```bash
cd android
gradle assembleDebug "-PskyDebugBaseUrl=https://$DOMAIN/api/v1/"
```

APK 내부 고정 URL, 비밀 API 키는 서버에만. Android 테스트 기기는 허용된 원본 IP/VPN, 정상 CA chain이 필요하다. 최종 공개 승인이 완료되면 동일 Wi-Fi/USB/수동 IP 없이 인터넷 접근 가능한 APK만 배포하는 설계다. 현재 Android SDK/Gradle 부재로 APK 없음. TLS 우회, 가짜 URL, 미승인 Release 사용 금지. 실제 앱 업데이트 `/app/version`은 승인 APK 부재 시 404를 유지한다. APK 등록/개인정보 내보내기 3종/알림 등록·철회 2종 총 6 REST 작업은 미등록. 알림은 FCM와 적법한 동의, export는 재인증·암호화 단기 보관·일회 토큰·파기 정책, 배포는 서명 검증과 승인 필요. 개인 기록 오프라인 동기화 및 지도 SDK 실기기 동작, 인앱 임베드/길찾기도 남아 있다.

## 8. 재검증 명령
소스 루트에서 `python -m pytest -q backend/tests`, `python -m scripts.validate_api_contract`, `python -m scripts.verify_task16_tls` (로컬 Nginx/OpenSSL/curl 필요), `python -m scripts.verify_task16_backup` (GPG 필요), `python -m scripts.verify_task15_jvm`, `python -m scripts.verify_task13_jvm`, `python -m scripts.check_task15_syntax`. TLS 테스트는 loopback 동적 포트의 임시 인증서를 이용한다. 실제 Docker/PG/Redis/Ollama/Android 검증은 별도 환경에서 실행한다.

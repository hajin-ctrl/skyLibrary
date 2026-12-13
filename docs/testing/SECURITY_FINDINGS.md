# TASK-18 제한적 코드·보안 점검 (개발 환경, 공개 불가)

대상은 TASK-17 ZIP의 실제 코드 및 설정. 전체 SAST, 침투 검사, 컨테이너 CVE 스캔 또는 독립 보안 감사가 아니다. 코드 문제 5개와 의존성 후보 변경을 반영했고 로컬 합성 테스트로 재검증했다. 운영 위험도와 실제 악용 가능성은 별도 실환경 검증 대상이다.

| ID | 관찰 및 수정 | 실제 검증 / 잔여 |
|---|---|---|
| F01 | JWT 비정규 Base64URL 표현 허용 가능성. 각 세그먼트 canonical 검증, HS256 서명 길이 제한 | 실제 설치 PyJWT 2.13.0에서 변형 입력 거부, 기존 세션 family 폐기 유지. 전체 JWT 라이브러리 감사 아님 |
| F02 | 인증 peer rate scope에 실제 URL UUID 사용 → 작업 operation_id 사용 | 임의 UUID 3개가 동일 버킷으로 귀속. 실제 PG 경쟁, proxy IP별 부하 및 rate table retention 필요 |
| F03 | 탈퇴·동의철회 및 관리자 비활성화 시 export/시험 알림 데이터가 만료 정리까지 남음 → 계정 잠금 내 암호문 제거 및 토큰 삭제 | SQLite 합성 철회/다른 계정 격리 테스트. 전체 계정·백업·Redis 파기와 동시성은 남음 |
| F04 | 비공개 Debug 버전 재조회 시 서명 증빙의 승인자 활성 역할 재확인이 누락됨 → 활성 SUPER_ADMIN 확인 | 합성 DB 서비스 검사, 실제 APK/승인/파일 서버 없음 |
| F05 | 보이지 않는 Unicode 형식문자로 긴급성 정규식 우회 가능 → 안전 분류 입력에서 Cf 제거 | 3개 합성 입력이 긴급 경로로 분류. 전문가 평가 및 다언어/자연어 범위 검증 필요 |
| F06 | 기존 dependency pin과 공지 취약 범위 일치: PyJWT, cryptography, pypdf | 공개 권고 4건 대조. 신규 후보 pin 3개 변경, 패키지 다운로드 실패로 설치/호환·전이 의존성 미검증. 취약점 해결 완료 아님 |

## 추가 잔여 위험
- MFA 복구·최고 관리자 인계는 구현하지 않음. 임의 우회 경로 추가 금지. 실제 운영에서는 두 독립 관리자의 승인, 복구 인증 및 감사 로그 필요.
- 인증 실패 시간 차이·실제 SMTP·refresh 경쟁·정책 철회/동시 조회·업로드 격리 및 악성 파일 탐지·원본 PDF/HWP 리소스 제한·RAG 출처 증빙 진위·공개 인덱스 활성화 경쟁·Redis 물리 삭제·오프라인 회수 시차는 남음.
- 실제 컨테이너 digest/SBOM·pip-audit/Trivy/Bandit·Android SDK dependency 검사, 공급망 및 OS CVE 감사 미실행. 기존 Python 전역 환경 pip check는 MoviePy/Pillow 충돌. 프로젝트 3.12 clean install 불가. 후보 패치 버전은 공개 PyPI에서 확인한 배포본이며 이 환경에 설치되지 않았다. 기존 테스트의 버전과 새 pin은 다르다.
- Android 전체 빌드와 Media3/Keystore/Room/WorkManager·지도·실기기 접근성 미검증. 현재 공식 인앱 임베드 및 도보 길찾기 미구현, 관리자 JSON UI, 위치 재전송만 부분 구현. FCM 실제 발송 금지.
- 로컬 135개 기본 gate 검사는 승인된 업무 요청의 완전한 정상 응답 검사와 다르다. 8 동시 loopback 요청은 DB/AI/운영 부하 검사와 다르다.

## 권고 출처
- PyJWT: https://github.com/advisories/GHSA-hxm8-2xgr-2p9m ; 후보 배포 https://pypi.org/project/PyJWT/2.15.1/
- cryptography: https://github.com/pyca/cryptography/security/advisories/GHSA-p423-j2cm-9vmq ; 후보 배포 https://pypi.org/project/cryptography/51.0.1/
- pypdf: https://github.com/py-pdf/pypdf/security/advisories/GHSA-qpxp-75px-xjcp ; https://github.com/py-pdf/pypdf/security/advisories/GHSA-j9r2-rv26-5qv2 ; 후보 배포 https://pypi.org/project/pypdf/7.3.1/

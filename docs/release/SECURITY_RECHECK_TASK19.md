# TASK-19 보안 재점검

- TASK-18에서 기록한 4개 권고 및 3개 후보 pin을 공개 권고/릴리스 문서에서 다시 대조했다. PyJWT GHSA-hxm8-2xgr-2p9m(CVE-2026-102269)은 2.14.0 수정판 기록 및 2.15.1 변경이력, cryptography GHSA-p423-j2cm-9vmq(CVE-2026-39892)는 46.0.7 수정판 기록과 51.0.1 배포, pypdf GHSA-qpxp-75px-xjcp는 6.9.1, GHSA-j9r2-rv26-5qv2는 7.1.1 수정판 기록과 7.3.1 릴리스를 확인했다. 후보가 이 네 권고의 수정 범위를 넘는 것과 모든 CVE가 해결된 것은 다르다.
- PyJWT 2.15.1 / cryptography 51.0.1 / pypdf 7.3.1 후보 pin 유지. clean venv에서 전체 requirements 설치 실패, 별도 venv의 세 후보 직접 설치도 실패. 기존 설치 버전 2.13.0 / 46.0.4 / 5.9.0으로 테스트했다. 전역 pip check는 MoviePy/Pillow 충돌로 실패. Python 3.12도 미확보.
- 최신 비공개 Debug 버전이 withdrawn 또는 미래/누락 날짜이면 이전 버전을 자동 제공하던 조회 정책 수정. 서명 증빙 확인 후 최신 DB 버전 및 시각 재확인 추가. 합성 SQLite 및 모의 HTTP 검사이며 실제 PG 동시성/다운로드 서버/기기 철회 전파는 미검증.
- 실제 Release APK용 읽기 전용 검사기 추가. 테스트는 도구 출력 파서 합성 및 파일 부재 확인. 실제 apksigner/aapt2/실제 APK는 없음. 서명·배포 승인 기능 아님. 운영 빌드/공개 차단 그대로 유지.
- 전체 컨테이너 SBOM/CVE/SAST/침투 감사 및 실제 운영 TLS/방화벽 검증은 미완료. 로컬 Python 인벤토리를 SBOM으로 표시하지 않음.

공개 자료 (2026-12-13 기준 재확인):
- https://github.com/jpadilla/pyjwt/security/advisories/GHSA-hxm8-2xgr-2p9m
- https://pyjwt.readthedocs.io/en/stable/changelog.html
- https://github.com/pyca/cryptography/security/advisories/GHSA-p423-j2cm-9vmq
- https://cryptography.io/en/stable/changelog/
- https://github.com/py-pdf/pypdf/security/advisories/GHSA-qpxp-75px-xjcp
- https://github.com/py-pdf/pypdf/security/advisories/GHSA-j9r2-rv26-5qv2
- https://github.com/py-pdf/pypdf/releases

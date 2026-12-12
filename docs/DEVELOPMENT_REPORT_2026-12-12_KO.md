# ERSEM–NEMO TEST 개발 보고서

> 문서판: 1.0 · 작성일: 2026-12-12  
> 대상 저장소: [ERSEM-NEMO-TEST](https://github.com/tndjs990608-star/ERSEM-NEMO-TEST), 기본 브랜치 main  
> **검토 기준 프로그램 코드 커밋:** [037a692a3543d9a45c2bf274f6fc3d03a55d3519](https://github.com/tndjs990608-star/ERSEM-NEMO-TEST/commit/037a692a3543d9a45c2bf274f6fc3d03a55d3519)  
> 검토 방식: GitHub 저장소의 Python 소스/README/워크플로/테스트를 직접 검토하고 GitHub Actions 실행 기록을 대조함. **실제 모델을 다운로드·컴파일·실행한 기록은 확보하지 못함.**

## 1. 개발 배경 및 목표

ESTUDIO에 3차원 해양 물리 모델 NEMO와 ERSEM을 결합하기 전에, 독립 저장소에서 NEMO–FABM–ERSEM의 기술적 호환성·컴파일·실행·출력을 검증하기 위한 시험 도구를 만들었다.

개발 목표는 세 단계로 나뉜다.

1. **도구 수준:** 의존성·소스를 준비하고 컴파일/실행 명령을 재현 가능하게 수행한다.
2. **결합 수준:** NEMO C1D + FABM + ERSEM + XIOS를 실제로 컴파일·실행하고 ERSEM 출력 변수를 확인한다.
3. **3D 확장 수준:** 검증된 결합을 기초로 NEMO 3D 해역 구성으로 확장한다.

**현재 입증된 수준은 1단계의 Python 코드 구조와 일부 단위 동작이다.** 2단계 실제 실행과 3단계 해역 모의는 검증되지 않았다.

## 2. 개발 범위 및 저장소 구성

| 경로 | 목적 | 구현 상태 |
|---|---|---|
| nemo_test.py | CLI, 모델 소스 확보, FABM 빌드, NEMO 빌드, 입력 준비, 실행, 출력 검증 | 작성 완료, 실모델 실행 미검증 |
| gui.py | Tkinter 단계별 실행 버튼·설정·로그 출력 | 작성 완료, GUI 구동 자체는 CI에서 시험하지 않음 |
| tests/test_nemo_test.py | 파일/설정/NetCDF 헤더 처리 등 독립 단위 테스트 | 8개 통과 |
| .github/workflows/python-checks.yml | Python 문법 검사, 단위 테스트, 상태 출력 | CI 통과 |
| README.md | Ubuntu 준비, XIOS 의존성, CLI/GUI 사용법 | 작성 완료 |
| .gitignore | 소스/바이너리/강제력/모델 결과 등 대용량 작업물 제외 | 설정 완료 |

컴파일된 NEMO, FABM 라이브러리, XIOS, forcing 자료, 실행 NetCDF는 Git 저장소에 포함되지 않는다. GitHub Release 0개, Actions artifact 0개로 확인하였다(2026-12-12 조회 기준).

## 3. 개발 이력(검토 기준 커밋까지)

| 날짜(UTC) | 커밋 | 변경 사항 |
|---|---|---|
| 2026-12-06 | f786047 | 기초 C1D 빌드/실행 CLI 작성 |
| 2026-12-06 | f48fd2f | Tkinter 7단계 실행 GUI 추가 |
| 2026-12-06 | 4fdab7a | 사용자 README와 외부 의존성 설명 |
| 2026-12-06 | 15c8cd9 | 최초 오프라인 회귀 테스트 |
| 2026-12-06 | a47873c | Python CI 워크플로 추가 |
| 2026-12-06 | d7e4223 | 실행 소스/결과 파일 .gitignore |
| 2026-12-06 | 8c1880d | 기존 NetCDF 결과를 검증하지 않도록 실행 마커 추가 |
| 2026-12-06 | 037a692 | 오래된 NetCDF 제외 회귀 테스트 추가 |

문서 생성 이외의 후속 기능 변경은 본 보고서 작성 과정에서 수행하지 않았다.

## 4. 핵심 기술 구현 평가

### 4.1 인터페이스/실행 관리

- GUI는 tkinter.ttk 버튼, 작업 폴더·XIOS 경로·코어·스텝 입력을 제공한다.
- subprocess의 stdout/stderr를 하나의 로그 화면에 표시한다.
- 작업 중 실행 버튼을 잠시 비활성화한다.
- CLI는 status, fetch, build-fabm, build-nemo, prepare, run, verify, all 명령으로 구성되어 있다.
- 명령별 상세 출력은 CLI에서 로그 파일로 누적 기록한다.

### 4.2 빌드 연결

- NEMO4.0-FABM: https://github.com/PlymouthMarineLaboratory/NEMO4.0-FABM.git
- FABM: https://github.com/fabm-model/fabm.git
- ERSEM: https://github.com/pmlmodelling/ersem.git
- FABM CMake의 FABM_HOST=nemo와 FABM_ERSEM_BASE를 지정한다.
- NEMO의 C1D_PAPA_FABM_ERSEM 구성, GNU arch 파일, mpif90, XIOS 및 libfabm을 사용하도록 구성한다.
- XIOS 2.5 설치는 외부 선행 작업이다.
- 별도 환경에서 실제로 이 세 소스의 현재 조합이 컴파일 가능한지는 확인되지 않았다.

### 4.3 실행과 결과

- C1D_PAPA_FABM_ERSEM의 EXPREF 설정과 공식 PAPA 강제력 자료를 사용한다.
- 기본 240 스텝과 MPI의 NEMO 1 프로세스 + XIOS 1 프로세스를 실행하도록 구성한다.
- 프로세스가 성공 종료했다면 마커를 남긴다.
- 검증은 NetCDF 헤더에 ERSEM N3_n, O2_o 변수가 선언되어 있는지 확인한다.
- 질산염·산소 수치의 시간 변화, 수직 구조, 유한값, 물질 보존은 평가하지 않는다.

## 5. 실측 검증 결과

**출처:** [최신 코드에 대한 GitHub Actions 실행 47660443438](https://github.com/tndjs990608-star/ERSEM-NEMO-TEST/actions/runs/47660443438)

| 검증 항목 | 결과 | 근거 |
|---|---|---|
| Python compileall 문법 검사 | PASS | CI syntax step 성공 |
| 오프라인 unittest 8개 | PASS(8/8) | CI 로그 Ran 8 tests, OK |
| CLI status 호출 | 명령 자체 성공 | CI 작업 실행 완료. 필수 도구는 일부 MISSING으로 출력 |
| Tkinter 실제 화면 표시 | 미시험 | CI는 gui.py를 compileall만 실행 |
| NEMO/FABM/ERSEM 다운로드 | 미시험 | CI가 fetch 수행하지 않음 |
| 실제 FABM–ERSEM Fortran 컴파일 | 미시험 | CI가 build-fabm 수행하지 않음 |
| 실제 NEMO–FABM–ERSEM 컴파일 | 미시험 | CI가 build-nemo 수행하지 않음 |
| NEMO+XIOS 실계산 | 미시험 | CI가 run 수행하지 않음 |
| 새 NetCDF 실제 생성 | 미시험 | 시뮬레이션이 실행되지 않음 |
| ERSEM 변수 실제 출력 | 미시험 | verify는 실제 생성물로 시험되지 않음 |
| 3차원 NEMO 계산 | 미구현 | C1D 시험만 대상 |

단위 테스트 8개 목록:
1. namelist 스텝·출력 주기 세 항목 변경
2. namelist 필수 키 누락 예외
3. 필수 파일 누락 예외
4. 악의적인 tar 상위 경로 차단
5. 일반 tar 파일 추출
6. GNU 아키텍처 파일 생성 문자열 확인
7. 이전 시점 NetCDF 제외
8. 가짜 ncdump 출력으로 지정 변수 탐색 및 심볼릭 링크 제외 확인

단위 테스트는 대부분 모의(mock) 출력이나 임시 파일을 사용한다. **8/8 PASS와 실제 ERSEM–NEMO 빌드 성공을 동일하게 취급하면 안 된다.**

## 6. 코드 검토로 발견한 위험 및 미완성 사항

| ID / 우선도 | 근거가 되는 현재 동작 | 영향 및 개선 방향 |
|---|---|---|
| R-01 / 최우선 | XIOS_HOME의 inc, libxios.a, 실행 파일을 확인하지만 XIOS는 자동 빌드하지 않음 | 첫 실계산의 필수 선행 작업이 남아 있음. XIOS 지원 버전/빌드 방법 확정 |
| R-02 / 최우선 | 첫 시뮬레이션은 NEMO C1D 물기둥이며 3D 격자가 없음 | NEMO–ERSEM 결합 여부는 시험할 수 있으나 3D 동작은 별도 검증 |
| R-03 / 높음 | 기본 fetch는 원격 브랜치의 현행 상태를 clone하며 REF를 지정하지 않으면 특정 호환 SHA가 고정되지 않음 | 재현성·API 호환 문제 가능. 실제 성공한 SHA 3종을 조합으로 고정 |
| R-04 / 높음 | Python CI에서는 NEMO 실제 컴파일/실행을 수행하지 않음 | 실모델 동작 미검증. 별도 Ubuntu/WSL 통합 테스트 수행 |
| R-05 / 높음 | status는 MISSING/NOT READY를 출력해도 비정상 종료를 강제하지 않음 | 환경 준비 완료로 오인 가능. 엄격 검사 결과/종료 코드 분리 |
| R-06 / 높음 | verify는 ncdump -h의 변수 선언만 확인 | 실제 농도값 결측·NaN·시간 크기 0도 탐지하지 못함. 수치/차원/유효값 검증 보강 |
| R-07 / 중간 | 입력 압축 해제 후 .nc/.nc4/.dat를 파일명 기준 run/에 심볼릭 링크 | 중복 파일명 또는 예상 밖 입력 계층 구조에서 누락 가능. 모든 참조 파일 검증 필요 |
| R-08 / 중간 | prepare는 세 namelist 키만 스텝에 따라 수정 | 변경한 실행 길이와 모든 강제력·출력 기간의 정합성 미검증 |
| R-09 / 중간 | GUI는 실행 중 버튼 비활성화만 하고 취소·timeout은 제공하지 않음 | MPI 정체 시 사용자 중지와 복구가 어려움 |
| R-10 / 중간 | 출력 성공 표시는 기본 파일 존재/헤더 수준이고 시각화 기능 없음 | 연구 결과 검토를 위한 시간·수직 그래프 및 정량 검사 필요 |
| R-11 / 중간 | 컴파일러/라이브러리 환경별 실제 호환성 시험이 없음 | XIOS·MPI·NetCDF·HDF5 ABI 불일치로 링크/실행 실패 가능 |
| R-12 / 낮음 | GUI 사용 여부에 따라 WSLg 및 Tkinter가 필요함 | CLI를 공식 폴백 경로로 유지할 필요 |

이 표의 위험은 코드에서 확인한 구조적 한계와 가능한 실패 원인에 대한 검토 결과이다. **각 위험이 실제로 오류를 일으켰다는 의미는 아니다.**

## 7. 권장 개발 순서 및 완료 기준

### 단계 A — 1D NEMO 결합 시험 환경 확정

- Ubuntu/WSL 배포판, gcc/gfortran, MPI, NetCDF, XIOS 버전/경로 기록
- 공식 소스 조합의 정확한 Git SHA 고정
- XIOS가 같은 도구체인으로 컴파일되었는지 확인
- **완료 기준:** 필요한 라이브러리/실행 파일 확인, 빌드 명령 정상 시작

### 단계 B — FABM/ERSEM 및 NEMO 컴파일 검증

- FABM_HOST=nemo, ERSEM 설정 검증
- NEMO C1D_PAPA_FABM_ERSEM 실행 파일 빌드
- 링커/컴파일 실패 로그 보존
- **완료 기준:** libfabm.a와 nemo.exe 생성, 빌드 로그에 중대한 오류 없음, 실행 파일 의존성 점검

### 단계 C — 최초 C1D 모의 검증

- 공식 Zenodo 강제력과 fabm.yaml, XIOS XML/namelist 대응 여부 확인
- NEMO+XIOS 실행 및 프로세스 종료 상태 확인
- 신규 NetCDF에서 시간/수직 차원과 N3_n, O2_o 실제 수치 검사
- **완료 기준:** 신규 NetCDF 생성, 변수 유한값 존재, 기대한 시간 스텝/출력 기간 일치

### 단계 D — 재현성과 결과 분석

- 입력/매개변수/소스 SHA 및 빌드 환경 manifest 작성
- 동일 입력 재실행에서 결과 재현성 검사
- 기본 시계열·수직 프로파일 및 예제와의 정성·정량 비교
- **완료 기준:** 동일 조건 재계산 및 해석 가능한 과학적 결과 확인

### 단계 E — 실제 3D로 확장

- 3D 구성(예: AMM7)을 별도로 정의
- 격자, 대기 강제력, 초기/경계 조건, 수평 수송, 병렬 계산 구성
- 관측·기준실험 비교 및 메모리/성능 검증
- **완료 기준:** 3D 격자 결과를 실제로 산출하고 ERSEM 상태 변수를 공간적으로 검증

## 8. 종합 판단

**현재 달성:** 독립 Python 실행 인터페이스, NEMO–FABM–ERSEM 최소 C1D 컴파일·실행 절차의 코드화, README, 8개 오프라인 테스트, GitHub CI.

**아직 달성하지 못한 핵심 목표:** 실제로 호환되는 NEMO/FABM/ERSEM/XIOS를 컴파일하고 실행하여, 정상적인 ERSEM 생지화학 NetCDF 결과를 확인하는 것.

따라서 현재 프로젝트를 **"NEMO–ERSEM 성공 검증 프로그램"**이 아니라 **"NEMO–ERSEM 결합 시험용 초기 프로토타입"**으로 분류한다. ESTUDIO에 NEMO 실행 엔진을 포함하는 결정은 실제 계산과 출력 검증 이후로 미루는 것이 타당하다.

## 9. 개발 보고서의 근거 자료

**저장소 및 CI**
- [프로그램 소스](../nemo_test.py)
- [Tkinter GUI](../gui.py)
- [단위 테스트](../tests/test_nemo_test.py)
- [GitHub Actions 워크플로](../.github/workflows/python-checks.yml)
- [프로그램 사양서](./PROGRAM_SPECIFICATION_KO.md)
- [검토 기준 코드 커밋](https://github.com/tndjs990608-star/ERSEM-NEMO-TEST/commit/037a692a3543d9a45c2bf274f6fc3d03a55d3519)
- [CI 통과 기록](https://github.com/tndjs990608-star/ERSEM-NEMO-TEST/actions/runs/47660443438)

**외부 공식 자료**
- [ERSEM: NEMO-ERSEM in a water column](https://ersem.readthedocs.io/en/latest/tutorials/nemo1d.html)
- [PML: NEMO4.0-FABM](https://github.com/PlymouthMarineLaboratory/NEMO4.0-FABM)
- [NEMO Consortium: C1D PAPA 입력(10.5281/zenodo.2640723)](https://zenodo.org/records/2640723)

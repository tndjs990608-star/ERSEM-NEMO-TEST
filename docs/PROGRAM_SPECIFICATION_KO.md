# ERSEM–NEMO TEST 프로그램 사양서

> 문서판: 1.0 · 작성일: 2026-12-12 · 상태: 현행 구현 기준(As-Is)  
> 기준 저장소: [tndjs990608-star/ERSEM-NEMO-TEST](https://github.com/tndjs990608-star/ERSEM-NEMO-TEST)  
> **검토 기준 코드 커밋:** [037a692a3543d9a45c2bf274f6fc3d03a55d3519](https://github.com/tndjs990608-star/ERSEM-NEMO-TEST/commit/037a692a3543d9a45c2bf274f6fc3d03a55d3519)  
> 문서 등록 후 main 커밋은 변경될 수 있으나 프로그램 사양은 위 코드 커밋을 기준으로 함.

## 1. 목적과 적용 범위

- **목적:** ESTUDIO에 3D NEMO 실행 엔진을 포함하기 전에 NEMO–FABM–ERSEM의 소스 확보, 컴파일, 결합 실행, 출력 확인 절차를 별도 프로젝트에서 시험한다.
- **실제 모델 구성:** Plymouth Marine Laboratory의 **NEMO4.0-FABM**에 포함된 **C1D_PAPA_FABM_ERSEM**.
- **해석 차원:** C1D는 1차원 수직 물기둥 예제이다. NEMO를 사용하는 예제라는 이유만으로 3D 모델 실행이 검증된 것은 아니다.
- **개발 형태:** Python 표준 라이브러리 기반 CLI + Tkinter GUI. 컴파일된 NEMO 앱을 저장소에 함께 배포하지 않는다.
- **독립성:** ESTUDIO 메인 프로그램 및 저장소의 소스, 빌드 스크립트는 변경하지 않는다.
- **버전 식별:** 코드 내부에 별도의 프로그램 릴리스 버전/태그는 없다. 기준 커밋으로 사양을 식별한다.

## 2. 시스템 구성

~~~text
Ubuntu / WSL2 Ubuntu
│
├─ 사용자 인터페이스
│  ├─ gui.py : Tkinter 버튼, 입력 항목, 로그
│  └─ nemo_test.py : argparse CLI 및 실행 단계
│
├─ 소스 구성
│  ├─ NEMO4.0-FABM (PML)
│  ├─ FABM
│  └─ ERSEM
│
├─ 컴파일/실행 의존성
│  ├─ gfortran, GNU 컴파일 환경, CMake, Make
│  ├─ Open MPI (mpif90, mpirun)
│  ├─ netCDF-C/Fortran, HDF5 관련 라이브러리
│  └─ XIOS 2.5 (별도 사전 빌드 필요)
│
└─ 실행 대상
   ├─ NEMO C1D + FABM + ERSEM 실행 파일 nemo.exe
   ├─ XIOS 서버 실행 파일 xios_server.exe
   ├─ PAPA 강제력/초기 입력 자료
   └─ NetCDF 모델 결과 및 실행 로그
~~~

ERSEM은 생지화학 반응, FABM은 생지화학 모듈 결합 인터페이스, NEMO는 해양 물리 및 수송 계산을 담당한다. XIOS는 입출력 서버이다.

## 3. 지원 환경 및 의존성

| 구분 | 현재 코드에 근거한 사양 |
|---|---|
| 운영체제 | Linux/Ubuntu 중심. Windows에서는 WSL2 Ubuntu 경유 사용을 설명함 |
| 권장 CPU 아키텍처 | x86_64 권장(README 표기), 다른 아키텍처는 미검증 |
| macOS M1 | 네이티브 빌드/실행 미지원 |
| Windows 네이티브 EXE | 제공하지 않음 |
| Python | 3.10 이상 필요(코드의 타입 표기와 pathlib 기능 기준). CI에서는 GitHub 제공 Python으로 검사 |
| UI | Tkinter; Linux 데스크톱 또는 WSLg 필요 |
| GUI 창 크기 | 기본 920×690, 최소 760×560 |
| 컴파일러/도구 | git, gcc/g++, gfortran, cmake, make, perl, mpif90, mpirun |
| 입출력 의존성 | NetCDF C/Fortran, HDF5, nf-config, ncdump |
| 모델 자체 | NEMO4.0-FABM, FABM, ERSEM 소스 별도 다운로드 |
| XIOS | XIOS 2.5의 inc/, lib/libxios.a, bin/xios_server.exe 요구 |
| 물리 입력 | NEMO 공식 INPUTS_C1D_PAPA_v4.0.tar |
| 하드웨어 최소 RAM/저장 공간 | 실제 빌드 성능 측정이 없어 확정할 수 없음 |
| 설치 형태 | 소스 저장소를 git clone하고 Ubuntu 패키지를 직접 설치 |

참고 패키지 설치 명령(README에 기재):

~~~bash
sudo apt update
sudo apt install -y git build-essential gfortran cmake make perl \
  openmpi-bin libopenmpi-dev libnetcdf-dev libnetcdff-dev \
  netcdf-bin libhdf5-openmpi-dev libboost-all-dev python3 python3-tk
~~~

**유의:** XIOS 자동 설치 기능은 없으며 NEMO와 XIOS의 MPI/컴파일러/NetCDF ABI 호환성을 사용자가 확보해야 한다.

## 4. GUI 명세

파일: [gui.py](../gui.py)

- 제목: "ERSEM–NEMO TEST | C1D 결합 시험".
- 상단 정보: C1D 수직 물기둥 시험이며 3D 해역 계산이 아님을 표시.
- 사용자 입력: 작업 폴더, XIOS 2.5 폴더, 빌드 코어 수, 시험 시간 스텝.
- 기본값: 작업 폴더 ~/ersem-nemo-test, 코어 수 2, 시간 스텝 240.
- 명령 버튼: 환경 상태, 소스 다운로드, FABM 빌드, NEMO 빌드, 입력 자료 준비, 모델 실행, 결과 검증.
- 출력: 실행 명령과 stdout/stderr를 보여주는 스크롤 가능한 텍스트 로그 및 상태 문구.
- 실행 제어: subprocess를 백그라운드 스레드에서 시작하고 GUI 메인 루프는 큐에서 메시지를 읽음. 진행 중에는 7개 단계 버튼을 비활성화함.
- **미구현:** 명시적 중지 버튼, 작업별 타임아웃, 자동 단계 전환, 시계열/NetCDF 그래프, 모델 설정 편집 UI, 3D 격자·지리정보 UI.

GUI는 외부 프로그램을 호출하는 실행 화면으로, 자체적으로 NEMO 생지화학 수치 계산을 수행하지 않는다.

## 5. CLI 기능/입출력 명세

파일: [nemo_test.py](../nemo_test.py)

공통 옵션:

| 옵션 | 기본값 | 의미 |
|---|---|---|
| --workspace | ~/ersem-nemo-test | 소스/빌드/입력/결과가 저장될 작업 루트 |
| --xios | 환경변수 XIOS_HOME 또는 미설정 | 미리 컴파일된 XIOS 디렉터리 |
| --jobs | 2 | 컴파일 병렬 작업 수, 정수 1 이상 |
| --steps | 240 | 모델 시간 스텝 수, 정수 1 이상 |
| action | 필수 | status/fetch/build-fabm/build-nemo/prepare/run/verify/all |

각 명령:

| 명령 | 입력/처리 | 출력/판정 |
|---|---|---|
| status | 운영체제, 실행 경로와 외부 도구/폴더 존재 확인 | 콘솔에 OK 또는 MISSING/NOT READY. **누락이 있어도 종료 코드 0이 될 수 있으므로 준비 완료 판정 도구로 사용하면 안 됨** |
| fetch | GitHub NEMO/FABM/ERSEM clone 또는 기존 폴더 재사용, 선택적 REF 환경변수 적용 | src/ 아래 3개 코드와 source-revisions.tsv |
| build-fabm | CMake FABM_HOST=nemo, FABM_ERSEM_BASE 적용 | install/fabm/lib/libfabm.a 존재 확인 |
| build-nemo | XIOS·FABM 경로가 포함된 GNU arch 파일 생성, makenemo 실행 | bin/nemo.exe 존재 확인 |
| prepare | 공식 EXPREF 복사, namelist_cfg의 nn_itend/nn_stock/nn_write 수정, Zenodo archive MD5 검사, 입력 링크 구성 | run/ 입력 폴더 구성 |
| run | 필수 입력·XIOS·NEMO 파일 검사 후 mpirun MPMD 실행(NEMO 1 + XIOS 1) | logs/simulation.log와 성공/시작 마커 |
| verify | 최근 정상 종료 마커 이후 변경된 비심볼릭 링크 .nc 파일을 ncdump -h로 검사 | 변수 N3_n, O2_o 존재 시 PASS |
| all | 위 단계를 순차적으로 호출 | 단계별 오류 발생 시 중단 |

명령 예시:

~~~bash
python3 nemo_test.py status
python3 nemo_test.py fetch
python3 nemo_test.py build-fabm
python3 nemo_test.py --xios "$XIOS_HOME" --jobs 2 build-nemo
python3 nemo_test.py --steps 240 prepare
python3 nemo_test.py --xios "$XIOS_HOME" run
python3 nemo_test.py verify
~~~

**주의:** status가 출력하는 MISSING은 사용자에게 정보를 제공할 뿐, 반드시 CLI 비정상 종료를 발생시키는 것은 아니다.

## 6. 작업 폴더 및 결과물

~~~text
~/ersem-nemo-test/
├─ src/nemo/
├─ src/fabm/
├─ src/ersem/
├─ build/fabm/
├─ install/fabm/lib/libfabm.a
├─ bin/nemo.exe
├─ downloads/INPUTS_C1D_PAPA_v4.0.tar
├─ inputs/                    # 압축 해제 강제력
├─ run/
│  ├─ fabm.yaml
│  ├─ namelist_cfg
│  ├─ iodef.xml
│  ├─ file_def_nemo.xml
│  ├─ 기타 원본 EXPREF 파일
│  ├─ 강제력 파일 심볼릭 링크
│  ├─ .ersem_nemo_run_started
│  ├─ .ersem_nemo_run_success
│  └─ *.nc                    # 실제 모델 실행에 성공했을 때만 생성될 수 있음
├─ logs/
│  ├─ fetch.log
│  ├─ fabm-build.log
│  ├─ nemo-build.log
│  └─ simulation.log
└─ source-revisions.tsv
~~~

프로그램 코드는 다운로드한 원본 소스를 별도 작업 폴더에 배치하고, 시뮬레이션 로그를 추가 기록(append)한다. 모델 결과 파일의 존재와 과학적 타당성을 보장하지 않는다.

## 7. 데이터/모델 조건

- **시험 구성:** NEMO의 C1D_PAPA_FABM_ERSEM.
- **물리 입력:** PAPA C1D 강제력 예제. ERSEM 공식 튜토리얼은 PAPA 해양물리와 L4 유래 생지화학 설정을 결합한 개념 검증 예제라고 설명한다.
- **아카이브:** Zenodo 기록 2640723의 INPUTS_C1D_PAPA_v4.0.tar.
- **MD5:** 1f4cf10c33148f4253749213c4dfebfa. 이는 파일 무결성 검사이지 디지털 서명이 아님.
- **시간:** 코드는 원본 namelist_cfg에서 nn_itend, nn_stock, nn_write를 기본 240으로 변경한다. 공식 설정의 rn_rdt=360초를 유지했다면 계산상 240 스텝은 24시간이다.
- **출력 확인 변수:** N3_n(산화 질소성 영양염), O2_o(용존 산소).
- **검증 강도:** NetCDF 헤더의 변수 선언 존재 확인. 수치값 유효성, 물질수지, 실제 관측과의 일치 여부는 검증하지 않는다.

## 8. 오류 처리·안전장치

- 외부 명령은 인수 배열로 호출하며 오류 종료 코드를 확인한다.
- 파일 누락, 도구 누락, XIOS 경로 오류, MD5 불일치, 강제력 부재를 메시지로 표시한다.
- tar 압축 해제 시 상위 디렉터리 이동과 심볼릭/하드 링크, 장치 항목을 차단한다.
- 이전 실행 결과를 재사용해 PASS가 되는 위험을 줄이기 위해 최근 실행 시작/성공 마커와 출력 수정 시각을 사용한다.
- GUI에서 같은 단계 버튼을 중복 실행하지 못하게 한다.
- 외부 명령의 프로세스별 자동 시간제한과 정상 종료 보장은 현재 제공하지 않는다.

## 9. 범위 외 기능

- 실제 3D NEMO 구성(AMM7/수평 격자/경계 조건/대규모 MPI)
- 해양 관측자료 비교, 민감도 분석, 과학적 모델 검증
- XIOS 빌드 자동화 및 모든 의존성 원클릭 설치
- 코드 서명된 Windows/macOS 설치 파일
- ESTUDIO GUI 연동 및 ESTUDIO 소스 수정
- 모델 전체 실행 성공을 보장하는 CI

## 10. 참조

1. [프로그램 코드 nemo_test.py](../nemo_test.py)
2. [GUI gui.py](../gui.py)
3. [README](../README.md)
4. [ERSEM 공식 NEMO 1D 튜토리얼](https://ersem.readthedocs.io/en/latest/tutorials/nemo1d.html)
5. [PML NEMO4.0-FABM](https://github.com/PlymouthMarineLaboratory/NEMO4.0-FABM)
6. [Zenodo NEMO 4.0 입력 자료](https://zenodo.org/records/2640723)
7. [GitHub Actions 검증 로그](https://github.com/tndjs990608-star/ERSEM-NEMO-TEST/actions/runs/47660443438)

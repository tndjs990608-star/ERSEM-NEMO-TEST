# ERSEM–NEMO TEST

## 프로그램 사양 및 개발 문서

- [프로그램 사양서 (한국어)](docs/PROGRAM_SPECIFICATION_KO.md) — 현재 GUI/CLI 기능, 운영 환경, 입력·출력, 구현 범위
- [개발 보고서 (2026-12-12)](docs/DEVELOPMENT_REPORT_2026-12-12_KO.md) — 구현 이력, 실제 검증 결과, 위험 항목, 향후 완료 기준

**현재 상태:** Python 검사는 통과했으나 NEMO–FABM–ERSEM 실제 컴파일과 실계산은 미검증입니다.


**목적:** ESTUDIO에 NEMO를 추가하기 전 NEMO 4.0 + FABM + ERSEM을 독립적으로 빌드하고 실행할 수 있는지 시험합니다. ESTUDIO 자체는 수정하지 않습니다.

> **중요:** 첫 번째 시험 대상은 NEMO의 C1D_PAPA_FABM_ERSEM, 즉 **1차원 수직 물기둥 구성**입니다. 실제로 NEMO 엔진과 ERSEM이 연결되는지 확인하기 위한 최소 결합 시험입니다. **3D 해류·공간분포를 검증하는 프로그램은 아닙니다.**

## 포함된 기능

| 단계 | CLI 명령 | 내용 |
|---|---|---|
| 1 | status | WSL Ubuntu 및 필수 도구/XIOS 상태 확인 |
| 2 | fetch | 공식 NEMO4.0-FABM, FABM, ERSEM 소스 확보 및 커밋 기록 |
| 3 | build-fabm | NEMO 호스트용 FABM–ERSEM 라이브러리 컴파일 |
| 4 | build-nemo | C1D_PAPA_FABM_ERSEM 결합 NEMO 실행 파일 빌드 |
| 5 | prepare | 공식 PAPA NetCDF 강제력 2 MB 다운로드/MD5 검증, 짧은 실행 설정 |
| 6 | run | NEMO 1개 + XIOS 1개 MPI 프로세스로 실행 |
| 7 | verify | 생성된 NetCDF에서 ERSEM의 N3_n(질산염), O2_o(산소) 변수 확인 |

GUI 파일(gui.py)을 실행하면 각 단계를 버튼으로 실행하고 로그를 볼 수 있습니다. GUI 없이 nemo_test.py로도 실행 가능합니다.

### 현재 지원 범위 및 제한

- 운영체제: **Ubuntu Linux / Windows WSL2 Ubuntu (x86_64 권장)**. Mac M1 네이티브 빌드 미지원.
- **XIOS 2.5는 별도 컴파일 후 경로를 지정해야 합니다.** 자동으로 설치하거나 검증된 XIOS를 배포하지 않습니다.
- 최초 소스 다운로드와 입력 자료 다운로드에는 인터넷이 필요합니다.
- 현재 코드는 구축 초기 버전입니다. **실제 NEMO/FABM/ERSEM 컴파일 및 모델 실행 성공은 아직 검증되지 않았습니다.** 환경별 컴파일 문제는 로그를 확인해 해결해야 합니다.
- GitHub Actions는 Python 문법/단위 검증만 수행하며 전체 NEMO 시뮬레이션은 실행하지 않습니다.

## 1. Ubuntu/WSL 설치

Ubuntu 터미널에서 아래 명령을 실행하세요. Windows PowerShell이 아니라 Ubuntu 쉘입니다.

~~~bash
sudo apt update
sudo apt install -y git build-essential gfortran cmake make perl \
  openmpi-bin libopenmpi-dev libnetcdf-dev libnetcdff-dev \
  netcdf-bin libhdf5-openmpi-dev libboost-all-dev python3 python3-tk
which gfortran cmake mpif90 nf-config ncdump mpirun
~~~

### XIOS 2.5 먼저 준비하기

NEMO 4.0은 XIOS 입출력 시스템을 사용합니다. 설치/컴파일은 [NEMO 4.0 + XIOS 2.5 참고 문서](https://nemo-related.readthedocs.io/en/latest/compilation_notes/nemo40.html) 및 [ERSEM 공식 NEMO 튜토리얼](https://ersem.readthedocs.io/en/stable/tutorials/nemo1d.html)을 참고하세요.

XIOS의 컴파일러, MPI, HDF5, NetCDF 설정은 NEMO와 호환되어야 합니다. XIOS 설치 폴더에 최소 다음 파일들이 있어야 합니다.

~~~text
xios-2.5/
├── inc/
├── lib/libxios.a
└── bin/xios_server.exe
~~~

오래된 XIOS SVN 저장소에 대한 접근은 현재 환경에 따라 실패할 수 있습니다. 이미 컴파일된 XIOS를 사용해도 되지만 현재 시스템과 ABI 호환성이 맞아야 합니다.

## 2. 실행 파일 받기

~~~bash
cd ~
git clone https://github.com/tndjs990608-star/ERSEM-NEMO-TEST.git
cd ERSEM-NEMO-TEST
~~~

### GUI로 실행

~~~bash
python3 gui.py
~~~

작업 폴더와 XIOS 2.5 설치 폴더를 선택하고 버튼 **1 → 7**을 차례로 클릭합니다. WSL에서는 WSLg 등 그래픽 환경이 필요합니다.

### CLI로 실행

~~~bash
export XIOS_HOME="$HOME/xios-2.5"  # 실제 XIOS 설치 경로로 수정

python3 nemo_test.py status
python3 nemo_test.py fetch
python3 nemo_test.py build-fabm
python3 nemo_test.py --xios "$XIOS_HOME" --jobs 2 build-nemo
python3 nemo_test.py --steps 240 prepare
python3 nemo_test.py --xios "$XIOS_HOME" run
python3 nemo_test.py verify
~~~

전체 단계를 한 번에 실행하려면:

~~~bash
python3 nemo_test.py --xios "$XIOS_HOME" all
~~~

기존 단계가 성공했다면 실패한 단계만 재실행할 수 있습니다. 실행 폴더를 자동 삭제하지 않습니다.

## 3. 결과와 작업 폴더

기본 작업 폴더는 사용자의 홈 디렉터리 아래 ersem-nemo-test입니다.

~~~text
~/ersem-nemo-test/
├── src/nemo/             # PML NEMO4.0-FABM
├── src/fabm/             # FABM
├── src/ersem/            # ERSEM
├── build/fabm/
├── install/fabm/
├── bin/nemo.exe
├── downloads/            # 공식 Zenodo 강제력
├── inputs/
├── run/                  # 실행 설정, NetCDF 입력과 출력
├── logs/                 # 단계별 빌드/실행 로그
└── source-revisions.tsv  # 실제 내려받은 Git 커밋
~~~

공식 입력 데이터는 [Zenodo NEMO 4.0 PAPA 자료](https://zenodo.org/records/2640723)의 INPUTS_C1D_PAPA_v4.0.tar(약 2 MB)입니다. 코드가 MD5 값 1f4cf10c33148f4253749213c4dfebfa를 확인합니다.

### 실행 성공 판정은 단계별로 구분

1. FABM 및 NEMO의 컴파일 성공은 실행 파일 준비에 해당합니다.
2. NEMO + XIOS 프로세스의 종료 코드 0은 계산 프로세스가 정상 종료했다는 의미입니다.
3. verify 단계가 생성된 NetCDF 안에서 N3_n과 O2_o를 발견해야 최소 결합 출력 검증을 통과합니다.
4. 물리·생지화학 결과가 과학적으로 타당한지는 별도의 관측/기준실험 비교가 필요합니다.

## 4. 재현성과 문제 보고

소스 버전은 source-revisions.tsv에 기록됩니다. 구체적인 커밋을 지정해야 할 경우 NEMO_REF, FABM_REF, ERSEM_REF 환경변수로 설정하고 fetch를 다시 실행하세요. 최신 코드 조합의 상호 호환성은 실제 빌드 결과로 확인해야 합니다.

빌드나 실행이 실패하면 다음 로그를 확인합니다.

- logs/fetch.log
- logs/fabm-build.log
- logs/nemo-build.log
- logs/simulation.log

실패 메시지와 Ubuntu 버전, gfortran/mpif90 버전, XIOS 버전을 함께 보관하세요.

## 5. 다음 단계: 실제 3차원 NEMO

C1D 결합 테스트를 통과하면 NEMO AMM7 등의 3D 구성을 별도의 작업으로 추가할 수 있습니다. 이때는 3D 격자, 수평 경계 조건, 대기 강제력, MPI 환경, XIOS 설정 및 대용량 출력 검증이 필요합니다. 첫 C1D 결과만으로 3D가 동작한다고 주장할 수 없습니다.

## 근거 자료

- [ERSEM 공식 NEMO C1D 튜토리얼](https://ersem.readthedocs.io/en/stable/tutorials/nemo1d.html)
- [PML NEMO4.0-FABM 코드](https://github.com/PlymouthMarineLaboratory/NEMO4.0-FABM)
- [NEMO 4.0 공식 예제 입력](https://zenodo.org/records/2640723)
- [XIOS 2.5 컴파일 안내](https://nemo-related.readthedocs.io/en/latest/compilation_notes/nemo40.html)

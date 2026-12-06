#!/usr/bin/env python3
"""Minimal NEMO 4.0 + FABM + ERSEM C1D coupling test on Ubuntu/WSL.

This is NOT a 3D ocean experiment. XIOS 2.5 must be built separately.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request

NEMO_URL = "https://github.com/PlymouthMarineLaboratory/NEMO4.0-FABM.git"
FABM_URL = "https://github.com/fabm-model/fabm.git"
ERSEM_URL = "https://github.com/pmlmodelling/ersem.git"
INPUT_URL = "https://zenodo.org/records/2640723/files/INPUTS_C1D_PAPA_v4.0.tar?download=1"
INPUT_MD5 = "1f4cf10c33148f4253749213c4dfebfa"
CONFIG = "C1D_PAPA_FABM_ERSEM"
BUILD_CONFIG = "C1D_PAPA_ESTUDIO_TEST"
EXPECTED = ("N3_n", "O2_o")


class TestError(RuntimeError):
    pass


def require(path: Path, explanation: str) -> Path:
    if not path.exists():
        raise TestError(f"{explanation}: {path}")
    return path


def command(argv: list[str], cwd: Path | None = None, env: dict | None = None,
            log: Path | None = None) -> None:
    shown = " ".join(str(x) for x in argv)
    print(f"\n$ {shown}", flush=True)
    if log:
        log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") if log else open(os.devnull, "w") as handle:
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, errors="replace",
                                bufsize=1)
        assert proc.stdout is not None
        for line in proc.stdout:
            print(line, end="", flush=True)
            if log:
                handle.write(line)
        code = proc.wait()
    if code:
        raise TestError(f"명령 실행 실패 (종료 코드 {code}). 위 로그를 확인하세요: {shown}")


def ubuntu_only() -> None:
    if not sys.platform.startswith("linux"):
        raise TestError("이 초기 버전은 Ubuntu Linux/Windows WSL Ubuntu 전용입니다.")
    if not shutil.which("gfortran"):
        raise TestError("gfortran이 없습니다. README의 Ubuntu 의존성 설치 명령부터 실행하세요.")


def tool(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise TestError(f"필수 도구를 찾지 못했습니다: {name} (README의 의존성 설치 참조)")
    return found


def xios_root(args) -> Path:
    value = args.xios or os.environ.get("XIOS_HOME")
    if not value:
        raise TestError("XIOS_HOME이 지정되지 않았습니다. --xios /path/to/xios-2.5 또는 환경변수를 설정하세요.")
    root = Path(value).expanduser().resolve()
    require(root / "inc", "XIOS include 폴더가 없습니다")
    require(root / "lib" / "libxios.a", "XIOS 라이브러리가 없습니다 (XIOS 2.5를 먼저 컴파일하세요)")
    return root


def source_root(args) -> Path:
    return Path(args.workspace).expanduser().resolve() / "src"


def repo_checkout(base: Path, name: str, url: str, rev: str | None, log: Path) -> None:
    dest = base / name
    if not (dest / ".git").is_dir():
        if dest.exists():
            raise TestError(f"비어 있지 않은 소스 폴더를 덮어쓰지 않습니다: {dest}")
        command([tool("git"), "clone", "--recurse-submodules", url, str(dest)], log=log)
    else:
        print(f"[기존 저장소 재사용] {dest}")
    if rev:
        command([tool("git"), "-C", str(dest), "fetch", "origin", rev], log=log)
        command([tool("git"), "-C", str(dest), "checkout", "--detach", "FETCH_HEAD"], log=log)
    sha = subprocess.check_output(["git", "-C", str(dest), "rev-parse", "HEAD"], text=True).strip()
    print(f"{name}: {sha}")


def fetch(args) -> None:
    ubuntu_only()
    tool("git")
    base = source_root(args)
    base.mkdir(parents=True, exist_ok=True)
    log = Path(args.workspace) / "logs" / "fetch.log"
    repo_checkout(base, "nemo", NEMO_URL, os.environ.get("NEMO_REF"), log)
    repo_checkout(base, "fabm", FABM_URL, os.environ.get("FABM_REF"), log)
    repo_checkout(base, "ersem", ERSEM_URL, os.environ.get("ERSEM_REF"), log)
    lines = []
    for key in ("nemo", "fabm", "ersem"):
        sha = subprocess.check_output(["git", "-C", str(base / key), "rev-parse", "HEAD"],
                                      text=True).strip()
        lines.append(f"{key}\t{sha}\n")
    (Path(args.workspace) / "source-revisions.tsv").write_text("".join(lines), encoding="utf-8")


def build_fabm(args) -> None:
    ubuntu_only()
    tool("cmake")
    src = source_root(args)
    require(src / "fabm" / "CMakeLists.txt", "FABM 소스가 없습니다. 먼저 fetch를 실행하세요")
    require(src / "ersem", "ERSEM 소스가 없습니다. 먼저 fetch를 실행하세요")
    home = Path(args.workspace).expanduser().resolve()
    build = home / "build" / "fabm"
    prefix = home / "install" / "fabm"
    log = home / "logs" / "fabm-build.log"
    command(["cmake", "-S", str(src / "fabm"), "-B", str(build),
             "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_Fortran_COMPILER=gfortran",
             "-DFABM_HOST=nemo", f"-DFABM_ERSEM_BASE={src / 'ersem'}",
             f"-DCMAKE_INSTALL_PREFIX={prefix}"], log=log)
    command(["cmake", "--build", str(build), "-j", str(args.jobs)], log=log)
    command(["cmake", "--install", str(build)], log=log)
    require(prefix / "lib" / "libfabm.a", "FABM 라이브러리를 찾지 못했습니다")
    print(f"[FABM–ERSEM 빌드 완료] {prefix}")


def config_arch(xios: Path, fabm: Path) -> str:
    """GNU/Linux adaptation of the upstream GCC_PMPC architecture."""
    nf_inc = subprocess.check_output(["nf-config", "--includedir"], text=True).strip()
    nf_libs = subprocess.check_output(["nf-config", "--flibs"], text=True).strip()
    if not nf_inc or not nf_libs:
        raise TestError("nf-config에서 NetCDF-Fortran 정보를 확인하지 못했습니다.")
    return f"""# Generated for ERSEM-NEMO-TEST: Ubuntu GNU compiler.
%XIOS_HOME           {xios}
%FABM_HOME           {fabm}
%NCDF_INC            -I{nf_inc}
%NCDF_LIB            {nf_libs} -lstdc++ -lz
%XIOS_INC            -I%XIOS_HOME/inc
%XIOS_LIB            -L%XIOS_HOME/lib -lxios
%FABM_INC            -I%FABM_HOME/include
%FABM_LIB            -L%FABM_HOME/lib -lfabm
%CPP                 cpp
%FC                  mpif90
%FCFLAGS             -fdefault-real-8 -O2 -fcray-pointer -ffree-line-length-none -fallow-argument-mismatch
%FFLAGS              %FCFLAGS
%LD                  %FC
%FPPFLAGS            -P -C -nostdinc -Dkey_nosignedzero %FABM_INC
%LDFLAGS             -lstdc++
%AR                  ar
%ARFLAGS             -rs
%MK                  make
%USER_INC            %XIOS_INC %NCDF_INC %FABM_INC
%USER_LIB            %XIOS_LIB %NCDF_LIB %FABM_LIB
"""


def build_nemo(args) -> None:
    ubuntu_only()
    for t in ("mpif90", "nf-config", "make", "perl"):
        tool(t)
    root = Path(args.workspace).expanduser().resolve()
    nemo = source_root(args) / "nemo"
    fabm = root / "install" / "fabm"
    xios = xios_root(args)
    require(nemo / "makenemo", "NEMO 소스가 없습니다. fetch를 먼저 실행하세요")
    require(fabm / "lib" / "libfabm.a", "FABM 빌드가 필요합니다")
    require(nemo / "cfgs" / CONFIG / f"cpp_{CONFIG}.fcm", "공식 ERSEM C1D 설정이 없습니다")
    arch = nemo / "arch" / "arch-ESTUDIO_GNU.fcm"
    arch.write_text(config_arch(xios, fabm), encoding="utf-8")
    env = os.environ.copy()
    env.update({"XIOS_HOME": str(xios), "FABM_HOME": str(fabm)})
    command(["bash", str(nemo / "makenemo"), "-m", "ESTUDIO_GNU",
             "-r", CONFIG, "-n", BUILD_CONFIG, "-j", str(args.jobs)],
            cwd=nemo, env=env, log=root / "logs" / "nemo-build.log")
    exe = nemo / "cfgs" / BUILD_CONFIG / "BLD" / "bin" / "nemo.exe"
    require(exe, "NEMO 빌드 후 실행 파일을 찾지 못했습니다")
    dest = root / "bin"
    dest.mkdir(exist_ok=True, parents=True)
    shutil.copy2(exe, dest / "nemo.exe")
    (dest / "nemo.exe").chmod(0o755)
    print(f"[NEMO–FABM–ERSEM 실행 파일 생성] {dest / 'nemo.exe'}")


def verify_archive(path: Path) -> None:
    md5 = hashlib.md5()  # Official Zenodo archive checksum (not a security signature).
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            md5.update(chunk)
    if md5.hexdigest() != INPUT_MD5:
        raise TestError(f"입력 자료 체크섬 불일치: {md5.hexdigest()} != {INPUT_MD5}")


def extract_safe(archive: Path, dest: Path) -> None:
    with tarfile.open(archive) as tf:
        target = dest.resolve()
        for member in tf.getmembers():
            candidate = (dest / member.name).resolve()
            if not candidate.is_relative_to(target) or member.issym() or member.islnk() or member.isdev():
                raise TestError(f"안전하지 않은 tar 항목: {member.name}")
        tf.extractall(dest, filter="data" if sys.version_info >= (3, 12) else None)


def shorten_namelist(content: str, steps: int) -> str:
    for key, val in (("nn_itend", steps), ("nn_stock", steps), ("nn_write", steps)):
        pat = re.compile(r"(?m)^(\s*" + key + r"\s*=\s*)\d+")
        content, count = pat.subn(lambda m: m.group(1) + str(val), content, count=1)
        if count != 1:
            raise TestError(f"namelist_cfg에서 {key}를 찾을 수 없습니다.")
    return content


def prepare(args) -> None:
    root = Path(args.workspace).expanduser().resolve()
    original = source_root(args) / "nemo" / "cfgs" / CONFIG / "EXPREF"
    require(original / "namelist_cfg", "NEMO 예제 설정이 없습니다. 먼저 fetch를 실행하세요")
    run = root / "run"
    run.mkdir(parents=True, exist_ok=True)
    for src in original.iterdir():
        if src.is_file():
            dest = run / ("fabm.yaml" if src.name.startswith("fabm.yaml.") else src.name)
            if dest.exists():
                print(f"[유지] {dest.name}")
            else:
                shutil.copy2(src, dest)
    namelist = run / "namelist_cfg"
    namelist.write_text(shorten_namelist(namelist.read_text(encoding="utf-8"), args.steps),
                        encoding="utf-8")
    archive = root / "downloads" / "INPUTS_C1D_PAPA_v4.0.tar"
    archive.parent.mkdir(parents=True, exist_ok=True)
    if not archive.exists():
        print(f"[공식 입력 자료 다운로드] {INPUT_URL}")
        urllib.request.urlretrieve(INPUT_URL, archive)
    verify_archive(archive)
    input_dir = root / "inputs"
    input_dir.mkdir(exist_ok=True, parents=True)
    extract_safe(archive, input_dir)
    linked = 0
    for src in input_dir.rglob("*"):
        if src.is_file() and src.suffix.lower() in (".nc", ".nc4", ".dat"):
            dst = run / src.name
            if not dst.exists():
                dst.symlink_to(src.resolve())
                linked += 1
    print(f"[입력 준비 완료] {run}; 연결한 강제력 파일 {linked}개")
    if linked == 0:
        raise TestError("압축에서 NetCDF 강제력 파일을 찾지 못했습니다. 압축 구조를 확인하세요.")
    print("참고: 이 구성은 NEMO 1D C1D 결합 시험이며 실제 3차원 유동 해석이 아닙니다.")


def run_model(args) -> None:
    ubuntu_only()
    tool("mpirun")
    root = Path(args.workspace).expanduser().resolve()
    run = root / "run"
    exe = require(root / "bin" / "nemo.exe", "NEMO 실행 파일이 없습니다")
    xios = require(xios_root(args) / "bin" / "xios_server.exe",
                   "XIOS 서버 실행 파일이 없습니다")
    for name in ("namelist_cfg", "fabm.yaml", "iodef.xml", "file_def_nemo.xml"):
        require(run / name, "실행 입력 자료가 누락되었습니다")
    require(next((p for p in run.glob("init_PAPASTATION*") if p.is_file()), run / "__missing__"),
            "PAPA 초기 자료를 찾지 못했습니다")
    # Use a run marker to exclude any output left by an earlier experiment.
    started, success = run / ".ersem_nemo_run_started", run / ".ersem_nemo_run_success"
    success.unlink(missing_ok=True)
    started.touch()
    # No shell interpolation; MPI starts one NEMO and one XIOS server process.
    command(["mpirun", "-np", "1", str(exe), ":", "-np", "1", str(xios)],
            cwd=run, log=root / "logs" / "simulation.log")
    success.touch()
    print("[프로세스 종료 코드 0] 데이터 검증을 위해 verify 명령을 실행하세요.")


def inspect_outputs(run: Path, after: float | None = None) -> tuple[list[str], list[str]]:
    ncdump = tool("ncdump")
    found: set[str] = set()
    files: list[str] = []
    for path in sorted(run.glob("*.nc")):
        if path.is_symlink():
            continue  # Ignore linked forcing inputs.
        if after is not None and path.stat().st_mtime < after:
            continue  # Ignore old model output from a previous experiment.
        result = subprocess.run([ncdump, "-h", str(path)], capture_output=True, text=True)
        if result.returncode:
            continue
        present = [v for v in EXPECTED if re.search(r"\b" + re.escape(v) + r"\s*\(", result.stdout)]
        if present:
            found.update(present)
            files.append(path.name)
    return sorted(found), files


def verify(args) -> None:
    root = Path(args.workspace).expanduser().resolve()
    run = root / "run"
    started = require(run / ".ersem_nemo_run_started", "실행 기록이 없습니다")
    require(run / ".ersem_nemo_run_success", "NEMO/XIOS 정상 종료 기록이 없습니다")
    found, files = inspect_outputs(run, after=started.stat().st_mtime)
    print(f"ERSEM 변수 발견: {found}; 출력 파일: {files}")
    if not all(v in found for v in EXPECTED):
        raise TestError(f"결합 출력 검증 실패: N3_n, O2_o 변수가 포함된 NetCDF가 필요합니다. 로그: {root / 'logs' / 'simulation.log'}")
    print("[PASS] NEMO NetCDF에서 ERSEM의 질산염(N3_n), 산소(O2_o) 변수를 확인했습니다.")


def status(args) -> None:
    root = Path(args.workspace).expanduser().resolve()
    print(f"OS: {sys.platform}, 작업 폴더: {root}")
    for name in ("git", "gfortran", "cmake", "make", "mpif90", "nf-config", "ncdump",
                 "mpirun", "perl"):
        print(f"{name:12s} {shutil.which(name) or 'MISSING'}")
    for name, path in (
        ("NEMO source", root / "src" / "nemo" / "makenemo"),
        ("FABM source", root / "src" / "fabm" / "CMakeLists.txt"),
        ("ERSEM source", root / "src" / "ersem"),
        ("FABM library", root / "install" / "fabm" / "lib" / "libfabm.a"),
        ("NEMO executable", root / "bin" / "nemo.exe"),
        ("Run directory", root / "run" / "fabm.yaml")):
        print(f"{name:18s} {'OK' if path.exists() else 'MISSING'}")
    try:
        print(f"XIOS: {xios_root(args)}")
    except TestError as exc:
        print(f"XIOS: NOT READY ({exc})")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="NEMO4-FABM-ERSEM 최소 1D 결합 시험 (Ubuntu/WSL)")
    p.add_argument("--workspace", type=Path, default=Path.home() / "ersem-nemo-test")
    p.add_argument("--xios", type=Path, help="빌드된 XIOS 2.5 홈 (inc/lib/bin)")
    p.add_argument("--jobs", type=int, default=2, help="컴파일 병렬 작업 수")
    p.add_argument("--steps", type=int, default=240, help="1일=240 스텝, NEMO C1D 초기 시험")
    p.add_argument("action", choices=["status", "fetch", "build-fabm", "build-nemo",
                                       "prepare", "run", "verify", "all"])
    args = p.parse_args(argv)
    if args.jobs < 1 or args.steps < 1:
        p.error("--jobs와 --steps는 1 이상이어야 합니다.")
    try:
        if args.action == "status":
            status(args)
        elif args.action == "fetch":
            fetch(args)
        elif args.action == "build-fabm":
            build_fabm(args)
        elif args.action == "build-nemo":
            build_nemo(args)
        elif args.action == "prepare":
            prepare(args)
        elif args.action == "run":
            run_model(args)
        elif args.action == "verify":
            verify(args)
        else:
            fetch(args)
            build_fabm(args)
            build_nemo(args)
            prepare(args)
            run_model(args)
            verify(args)
    except (TestError, FileNotFoundError, subprocess.CalledProcessError,
            OSError) as exc:
        print(f"\n[FAIL] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

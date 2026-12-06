#!/usr/bin/env python3
"""Small Tkinter launcher for the CLI. Needs an Ubuntu desktop or WSLg."""
from __future__ import annotations

import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

BASE = Path(__file__).resolve().parent
ACTIONS = [
    ("1. 환경 및 설치 상태 확인", "status"),
    ("2. 공식 NEMO / FABM / ERSEM 소스 받기", "fetch"),
    ("3. FABM + ERSEM 빌드", "build-fabm"),
    ("4. NEMO + FABM 빌드", "build-nemo"),
    ("5. 공식 입력 자료 준비 (Zenodo)", "prepare"),
    ("6. NEMO + XIOS 실행", "run"),
    ("7. ERSEM NetCDF 출력 검증", "verify"),
]


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ERSEM–NEMO TEST | C1D 결합 시험")
        self.geometry("920x690")
        self.minsize(760, 560)
        self.workspace = tk.StringVar(value=str(Path.home() / "ersem-nemo-test"))
        self.xios = tk.StringVar(value=os.environ.get("XIOS_HOME", ""))
        self.jobs = tk.StringVar(value="2")
        self.steps = tk.StringVar(value="240")
        self.events: queue.Queue[tuple[str, str]] = queue.Queue()
        self.busy = False
        self.controls: list[ttk.Button] = []
        self.build_view()
        self.after(100, self.poll_events)

    def build_view(self):
        outer = ttk.Frame(self, padding=14)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="NEMO 4.0 · FABM · ERSEM 결합 검증",
                  font=("Sans", 17, "bold")).pack(anchor="w")
        ttk.Label(outer,
                  text="공식 C1D_PAPA_FABM_ERSEM 예제입니다. NEMO–ERSEM 결합 확인용이며 3D 해역 계산은 아닙니다.",
                  wraplength=850).pack(anchor="w", pady=(4, 14))
        form = ttk.Frame(outer)
        form.pack(fill="x")
        for row, (title, variable, choose) in enumerate([
            ("작업 폴더", self.workspace, self.pick_workspace),
            ("빌드된 XIOS 2.5 폴더", self.xios, self.pick_xios),
        ]):
            ttk.Label(form, text=title).grid(row=row, column=0, sticky="w", padx=4, pady=4)
            ttk.Entry(form, textvariable=variable).grid(row=row, column=1, sticky="ew", padx=4, pady=4)
            ttk.Button(form, text="선택", command=choose).grid(row=row, column=2, padx=4)
        form.columnconfigure(1, weight=1)
        options = ttk.Frame(outer)
        options.pack(fill="x", pady=(4, 10))
        ttk.Label(options, text="빌드 코어 수").pack(side="left")
        ttk.Entry(options, textvariable=self.jobs, width=7).pack(side="left", padx=(6, 20))
        ttk.Label(options, text="시험 시간 스텝").pack(side="left")
        ttk.Entry(options, textvariable=self.steps, width=8).pack(side="left", padx=6)
        ttk.Label(options, text="240 = 1일 (360초/스텝)").pack(side="left", padx=6)

        buttons = ttk.LabelFrame(outer, text="단계별 실행", padding=10)
        buttons.pack(fill="x")
        for index, (title, action) in enumerate(ACTIONS):
            btn = ttk.Button(buttons, text=title, command=lambda a=action: self.start(a))
            btn.grid(row=index // 2, column=index % 2, sticky="ew", padx=5, pady=4)
            self.controls.append(btn)
        buttons.columnconfigure(0, weight=1)
        buttons.columnconfigure(1, weight=1)
        ttk.Label(outer, text="실행 로그").pack(anchor="w", pady=(12, 4))
        region = ttk.Frame(outer)
        region.pack(fill="both", expand=True)
        self.log = tk.Text(region, font=("Consolas", 10), wrap="word", state="disabled")
        bar = ttk.Scrollbar(region, command=self.log.yview)
        self.log.configure(yscrollcommand=bar.set)
        self.log.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        self.state = tk.StringVar(value="준비됨 · 각 버튼은 이전 단계 성공 후 실행하세요.")
        ttk.Label(outer, textvariable=self.state).pack(anchor="w", pady=(7, 0))

    def pick_workspace(self):
        value = filedialog.askdirectory(initialdir=self.workspace.get() or str(Path.home()))
        if value:
            self.workspace.set(value)

    def pick_xios(self):
        value = filedialog.askdirectory(initialdir=self.xios.get() or str(Path.home()))
        if value:
            self.xios.set(value)

    def append(self, value):
        self.log.configure(state="normal")
        self.log.insert("end", value)
        self.log.see("end")
        self.log.configure(state="disabled")

    def start(self, action):
        if self.busy:
            return
        try:
            jobs, steps = int(self.jobs.get()), int(self.steps.get())
            if jobs < 1 or steps < 1:
                raise ValueError
        except ValueError:
            messagebox.showerror("설정 오류", "코어 수와 스텝 수는 1 이상의 정수여야 합니다.")
            return
        command = [
            sys.executable, str(BASE / "nemo_test.py"),
            "--workspace", self.workspace.get(),
            "--jobs", str(jobs), "--steps", str(steps),
        ]
        if self.xios.get().strip():
            command += ["--xios", self.xios.get().strip()]
        command.append(action)
        self.busy = True
        self.state.set(f"진행 중: {action}")
        for button in self.controls:
            button.configure(state="disabled")
        self.append(f"\n{'=' * 64}\n$ {' '.join(command)}\n")
        threading.Thread(target=self.worker, args=(command,), daemon=True).start()

    def worker(self, cmd):
        try:
            proc = subprocess.Popen(cmd, cwd=BASE, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, errors="replace",
                                    bufsize=1)
            assert proc.stdout is not None
            for line in proc.stdout:
                self.events.put(("log", line))
            code = proc.wait()
            self.events.put(("done", f"완료 (종료 코드 {code})" if code == 0
                             else f"실패 (종료 코드 {code}) · 로그를 확인하세요."))
        except OSError as exc:
            self.events.put(("done", f"실행 오류: {exc}"))

    def poll_events(self):
        try:
            while True:
                typ, value = self.events.get_nowait()
                if typ == "log":
                    self.append(value)
                elif typ == "done":
                    self.append("\n" + value + "\n")
                    self.state.set(value)
                    self.busy = False
                    for button in self.controls:
                        button.configure(state="normal")
        except queue.Empty:
            pass
        self.after(100, self.poll_events)


if __name__ == "__main__":
    App().mainloop()

#!/usr/bin/env python3
"""
Highlands Coffee WAN/LAN Interactive Scenario Runner GUI (Windows Desktop)
Shows the complete list of all 14 Scenarios (KB1 -> KB13 + KB14 OSPF Scale 850->1007 + GNS3 Live Demo),
lets the user click ONE button to run ALL scenarios sequentially with live streaming CLI logs,
real-time PASS/FAIL status badges, progress bar, and individual scenario execution!
"""

import os
import queue
import subprocess
import threading
import time
import tkinter as tk
from tkinter import ttk, scrolledtext

def to_wsl_path(path):
    """D:\\dir\\file -> /mnt/d/dir/file (đường dẫn trên WSL)."""
    drive, rest = os.path.splitdrive(os.path.abspath(path))
    return f"/mnt/{drive[0].lower()}{rest}".replace("\\", "/") if drive else rest


RUN_KB_SCRIPT = to_wsl_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts", "run_single_kb.py"))

SCENARIOS = [
    ("KB1",  "KB1 – [GNS3] Mạng nội bộ CH-HN001 & chịu lỗi đứt cáp WAN"),
    ("KB2",  "KB2 – [GNS3] GRE over IPsec AES-256 & POS → Server 3 (3 miền)"),
    ("KB3",  "KB3 – [GNS3] OSPF FULL (gồm Tun901–903) & Tổng hợp tuyến /14"),
    ("KB4",  "KB4 – [GNS3] Local breakout NAT (SAAS) & VPN giữ IP gốc"),
    ("KB5",  "KB5 – [GNS3] Hỏng EDGE1, ISP1 (trả về Tun901), EDGE2"),
    ("KB6",  "KB6 – [GNS3] Hỏng đơn lẻ Tunnel0 tại CH-HN001 → Tunnel1"),
    ("KB7",  "KB7 – [GNS3] LAN Trụ sở & dự phòng định tuyến CORE1/CORE2"),
    ("KB8",  "KB8 – [GNS3] Ma trận phân quyền bảo mật + Tunnel ACL & WAN FW"),
    ("KB9",  "KB9 – [GNS3] Kiểm soát quyền quản trị SSH (chỉ PC-IT; chặn Telnet/HTTP)"),
    ("KB10", "KB10 – [GNS3] Giám sát tập trung: NTP, Syslog 4/4, SNMP + ACL 5/5"),
    ("KB11", "KB11 – [GNS3] Mở rộng sống CH-HN300 (8/8 VPN AES-256, 3 /14)"),
    ("KB12", "KB12 – [GNS3] Chịu tải & QoS TH-A → TH-E (iperf3 + tc HTB)"),
    ("KB13", "KB13 – [GNS3] 30 máy Wi-Fi khách (Trước Fix 10M FAIL → Sau Fix 18M PASS)"),
    ("KB14", "KB14 – [GNS3] Tải OSPF sống: 850 CH → Mở rộng +157 (= 1.007 CH)"),
]


class ScenarioRunnerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("GNS3 3.1.0a8 LIVE — Trình chạy 14 Kịch bản trực tiếp trên GNS3 (850 → 1.007 CH)")
        self.geometry("1280x760")
        self.configure(bg="#0f172a")

        self.running = False
        self.stop_flag = False
        self.current_proc = None
        self.log_q = queue.Queue()
        self.row_widgets = {}
        self.vars = {}

        self._build_ui()
        self.after(100, self._poll_queue)

    def _build_ui(self):
        # Top Header & Controls
        top = tk.Frame(self, bg="#1e293b", pady=10, padx=14)
        top.pack(fill="x")

        tk.Label(
            top,
            text="GNS3 3.1.0a8 LIVE — CHẠY TRỰC TIẾP KB1 → KB14 TRÊN PROJECT Highlands-Coffee-850-to-1007-LIVE",
            bg="#1e293b", fg="#38bdf8", font=("Segoe UI", 13, "bold"),
        ).pack(anchor="w")

        ctrl = tk.Frame(top, bg="#1e293b", pady=8)
        ctrl.pack(fill="x")

        self.btn_run_all = tk.Button(
            ctrl, text="▶  CHẠY TẤT CẢ LIỀN MẠCH TRÊN GNS3 (KB1 → KB14)", command=self.run_all,
            bg="#16a34a", fg="white", font=("Segoe UI", 10, "bold"), padx=14, pady=6, relief="flat", cursor="hand2"
        )
        self.btn_run_all.pack(side="left", padx=(0, 8))

        self.btn_run_sel = tk.Button(
            ctrl, text="▶  Chạy các mục đã tích", command=self.run_selected,
            bg="#2563eb", fg="white", font=("Segoe UI", 10, "bold"), padx=12, pady=6, relief="flat", cursor="hand2"
        )
        self.btn_run_sel.pack(side="left", padx=(0, 8))

        self.btn_stop = tk.Button(
            ctrl, text="⏹  Dừng", command=self.stop_run, state="disabled",
            bg="#dc2626", fg="white", font=("Segoe UI", 10, "bold"), padx=12, pady=6, relief="flat", cursor="hand2"
        )
        self.btn_stop.pack(side="left", padx=(0, 14))

        tk.Button(
            ctrl, text="Chọn tất cả", command=lambda: self._toggle_all(True),
            bg="#334155", fg="#e2e8f0", font=("Segoe UI", 9), padx=8, pady=5, relief="flat"
        ).pack(side="left", padx=3)
        tk.Button(
            ctrl, text="Bỏ chọn", command=lambda: self._toggle_all(False),
            bg="#334155", fg="#e2e8f0", font=("Segoe UI", 9), padx=8, pady=5, relief="flat"
        ).pack(side="left", padx=3)
        tk.Button(
            ctrl, text="Xóa Log", command=self._clear_log,
            bg="#334155", fg="#e2e8f0", font=("Segoe UI", 9), padx=8, pady=5, relief="flat"
        ).pack(side="left", padx=3)

        self.lbl_summary = tk.Label(
            ctrl, text="Trạng thái: Sẵn sàng  |  PASS: 0/0", bg="#1e293b", fg="#facc15", font=("Segoe UI", 10, "bold")
        )
        self.lbl_summary.pack(side="right")

        # Progress bar
        self.progress = ttk.Progressbar(self, mode="determinate")
        self.progress.pack(fill="x", padx=12, pady=(6, 4))

        # Main Split Pane: Left Scenario List, Right Live Log Console
        body = tk.Frame(self, bg="#0f172a")
        body.pack(fill="both", expand=True, padx=12, pady=6)

        left_wrap = tk.Frame(body, bg="#161b22", bd=1, relief="solid")
        left_wrap.pack(side="left", fill="y", padx=(0, 10))

        tk.Label(
            left_wrap, text="  DANH SÁCH KỊCH BẢN KIỂM THỬ (CHẠY LẦN LƯỢT)",
            bg="#1e293b", fg="#93c5fd", font=("Segoe UI", 10, "bold"), anchor="w", pady=7
        ).pack(fill="x")

        list_frame = tk.Frame(left_wrap, bg="#161b22", padx=6, pady=4)
        list_frame.pack(fill="both", expand=True)

        for code, title in SCENARIOS:
            row = tk.Frame(list_frame, bg="#161b22", pady=3)
            row.pack(fill="x")

            var = tk.BooleanVar(value=True)
            self.vars[code] = var
            cb = tk.Checkbutton(row, variable=var, bg="#161b22", activebackground="#161b22", selectcolor="#0f172a")
            cb.pack(side="left")

            btn_one = tk.Button(
                row, text="▶", command=lambda c=code: self.run_single(c),
                bg="#1f2937", fg="#38bdf8", font=("Segoe UI", 8, "bold"), width=3, relief="flat", cursor="hand2"
            )
            btn_one.pack(side="left", padx=(0, 6))

            lbl_name = tk.Label(row, text=title, bg="#161b22", fg="#e2e8f0", font=("Segoe UI", 9), anchor="w", width=54)
            lbl_name.pack(side="left", fill="x")

            lbl_stat = tk.Label(row, text="⏸ Chờ", bg="#161b22", fg="#94a3b8", font=("Segoe UI", 9, "bold"), width=13, anchor="e")
            lbl_stat.pack(side="right", padx=(4, 4))

            self.row_widgets[code] = (row, lbl_name, lbl_stat)

        # Right Live Log Console
        right_wrap = tk.Frame(body, bg="#0d1117", bd=1, relief="solid")
        right_wrap.pack(side="right", fill="both", expand=True)

        tk.Label(
            right_wrap, text="  NHẬT KÝ CHẠY TRỰC TIẾP (LIVE CLI OUTPUT — GNS3 3.1.0a8 TRỰC TIẾP)",
            bg="#1e293b", fg="#86efac", font=("Segoe UI", 10, "bold"), anchor="w", pady=7
        ).pack(fill="x")

        self.txt_log = scrolledtext.ScrolledText(
            right_wrap, bg="#0d1117", fg="#e6edf3", insertbackground="white",
            font=("Consolas", 10), wrap="word", relief="flat", padx=10, pady=8
        )
        self.txt_log.pack(fill="both", expand=True)
        self.txt_log.tag_config("hdr", foreground="#38bdf8", font=("Consolas", 10, "bold"))
        self.txt_log.tag_config("pass", foreground="#4ade80", font=("Consolas", 10, "bold"))
        self.txt_log.tag_config("fail", foreground="#f87171", font=("Consolas", 10, "bold"))

        self._append_log("Sẵn sàng! Nhấn nút xanh '▶ CHẠY TẤT CẢ LIỀN MẠCH' ở trên để chạy lần lượt toàn bộ kịch bản.\n"
                         "Mẹo: Đặt cửa sổ này cạnh cửa sổ GNS3 để xem song song sơ đồ 35 thiết bị và kết quả kiểm thử!\n", "hdr")

    def _toggle_all(self, val):
        for v in self.vars.values():
            v.set(val)

    def _clear_log(self):
        self.txt_log.delete("1.0", "end")

    def _append_log(self, text, tag=None):
        self.txt_log.insert("end", text, tag)
        self.txt_log.see("end")

    def _set_row_state(self, code, status_text, fg, row_bg="#161b22"):
        row, lbl_name, lbl_stat = self.row_widgets[code]
        row.configure(bg=row_bg)
        lbl_name.configure(bg=row_bg)
        lbl_stat.configure(text=status_text, fg=fg, bg=row_bg)

    def _poll_queue(self):
        while not self.log_q.empty():
            kind, payload = self.log_q.get_nowait()
            if kind == "log":
                txt, tag = payload
                self._append_log(txt, tag)
            elif kind == "state":
                code, st, fg, bg = payload
                self._set_row_state(code, st, fg, bg)
            elif kind == "progress":
                done, total, passed = payload
                self.progress["maximum"] = max(total, 1)
                self.progress["value"] = done
                self.lbl_summary.configure(text=f"Tiến độ: {done}/{total}  |  PASS: {passed}/{done}")
            elif kind == "done":
                self.running = False
                self.btn_run_all.configure(state="normal")
                self.btn_run_sel.configure(state="normal")
                self.btn_stop.configure(state="disabled")
        self.after(80, self._poll_queue)

    def run_all(self):
        self._start_queue([c for c, _ in SCENARIOS])

    def run_selected(self):
        chosen = [c for c, _ in SCENARIOS if self.vars[c].get()]
        if chosen:
            self._start_queue(chosen)

    def run_single(self, code):
        if not self.running:
            self._start_queue([code])

    def stop_run(self):
        self.stop_flag = True
        if self.current_proc and self.current_proc.poll() is None:
            try:
                self.current_proc.terminate()
            except Exception:
                pass
        self.log_q.put(("log", ("\n[ĐÃ DỪNG THEO YÊU CẦU NGƯỜI DÙNG]\n", "fail")))

    def _start_queue(self, codes):
        if self.running:
            return
        self.running = True
        self.stop_flag = False
        self.btn_run_all.configure(state="disabled")
        self.btn_run_sel.configure(state="disabled")
        self.btn_stop.configure(state="normal")
        for c in codes:
            self._set_row_state(c, "⏸ Chờ", "#94a3b8", "#161b22")
        threading.Thread(target=self._worker, args=(codes,), daemon=True).start()

    def _worker(self, codes):
        total = len(codes)
        passed = 0
        done = 0
        self.log_q.put(("progress", (0, total, 0)))

        for idx, code in enumerate(codes, start=1):
            if self.stop_flag:
                break
            title = dict(SCENARIOS)[code]
            self.log_q.put(("state", (code, "🔄 Đang chạy...", "#facc15", "#1e293b")))
            self.log_q.put(("log", (f"\n{'='*78}\n[{idx}/{total}] BẮT ĐẦU: {title}\n{'='*78}\n", "hdr")))

            t0 = time.time()
            cmd = [
                "wsl", "-d", "Ubuntu", "-u", "root", "--",
                "python3", "-u",
                RUN_KB_SCRIPT,
                code,
            ]
            try:
                proc = subprocess.Popen(
                    cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace",
                    creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
                )
                self.current_proc = proc
                for line in proc.stdout:
                    tag = "pass" if "=> PASS" in line or "(PASS)" in line else ("fail" if "=> FAIL" in line or "(FAIL)" in line else None)
                    self.log_q.put(("log", (line, tag)))
                rc = proc.wait()
            except Exception as e:
                self.log_q.put(("log", (f"Lỗi thực thi: {e}\n", "fail")))
                rc = 1

            dt = round(time.time() - t0, 1)
            done += 1
            if rc == 0:
                passed += 1
                self.log_q.put(("state", (code, f"✅ PASS ({dt}s)", "#4ade80", "#052e16")))
                self.log_q.put(("log", (f"---> KẾT QUẢ {code}: ✅ PASS trong {dt}s\n", "pass")))
            else:
                self.log_q.put(("state", (code, f"❌ FAIL ({dt}s)", "#f87171", "#450a0a")))
                self.log_q.put(("log", (f"---> KẾT QUẢ {code}: ❌ FAIL trong {dt}s\n", "fail")))
            self.log_q.put(("progress", (done, total, passed)))

        self.log_q.put(("log", (f"\n{'#'*78}\nHOÀN TẤT TOÀN BỘ CHUỖI KIỂM THỬ: {passed}/{done} KỊCH BẢN PASS!\n{'#'*78}\n", "pass" if passed == done else "fail")))
        self.log_q.put(("done", None))


if __name__ == "__main__":
    app = ScenarioRunnerApp()
    app.mainloop()

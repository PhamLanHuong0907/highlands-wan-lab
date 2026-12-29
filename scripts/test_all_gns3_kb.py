import subprocess
import sys
import time

SCRIPT = "/mnt/c/Users/MALV2025/.gemini/antigravity/scratch/highlands-wan-lab/scripts/run_single_kb.py"
KBS = sys.argv[1:] if len(sys.argv) > 1 else [f"KB{i}" for i in range(1, 15)]

results = []
for kb in KBS:
    t0 = time.time()
    print(f"\n================ {kb} ================", flush=True)
    p = subprocess.run([sys.executable, "-u", SCRIPT, kb], text=True)
    dt = time.time() - t0
    status = "PASS" if p.returncode == 0 else f"FAIL(rc={p.returncode})"
    results.append((kb, status, dt))
    print(f">>> SUMMARY {kb}: {status} ({dt:.1f}s)", flush=True)

print("\n================ FINAL SUMMARY ================", flush=True)
passed = sum(1 for _, s, _ in results if s == "PASS")
for kb, s, dt in results:
    print(f"  {kb:5s}: {s:12s} ({dt:.1f}s)", flush=True)
print(f"TOTAL: {passed}/{len(results)} PASS", flush=True)
sys.exit(0 if passed == len(results) else 1)

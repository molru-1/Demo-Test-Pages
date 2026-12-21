"""켜 둔 검색 서버에 동시 요청을 걸어 본다 (로컬 전용, 외부 API·AWS 없음).

  .venv/bin/python load_test.py --url http://localhost:8000 --mode vector --levels 1,4,16,32,64 --seconds 15

동시 사용자 수(levels)마다 정해진 시간 동안 쉬지 않고 요청을 보내고 처리량·응답 시간·오류,
서버 프로세스 CPU·메모리, DB CPU, DB 연결 수 최대를 잰다.
--stt-every N 을 주면 N초마다 /api/stt 요청을 1건 섞는다(느린 STT가 검색을 막는지 보기).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import subprocess
import threading
import time
from pathlib import Path

import httpx
import psutil

HERE = Path(__file__).parent
DB = "voice-search-db"


def server_proc(port: int) -> psutil.Process:
    pid = subprocess.run(["lsof", "-ti", f"tcp:{port}", "-sTCP:LISTEN"], capture_output=True, text=True).stdout.split()
    if not pid:
        raise SystemExit(f"포트 {port}에서 듣는 서버를 못 찾았어요")
    return psutil.Process(int(pid[0]))  # 맥은 psutil.net_connections에 관리자 권한이 필요해서 lsof 사용


def db_cpu_us() -> int:
    return int(subprocess.run(["docker", "exec", DB, "cat", "/sys/fs/cgroup/cpu.stat"], capture_output=True, text=True).stdout.split()[1])


def db_conns() -> int:
    out = subprocess.run(["docker", "exec", DB, "psql", "-U", "postgres", "-Atc",
                          "select count(*) from pg_stat_activity where datname='voicesearch'"], capture_output=True, text=True).stdout
    return int(out.strip().splitlines()[-1]) if out.strip() else -1


class Sampler(threading.Thread):
    """서버(워커 프로세스 포함) RSS 합·CPU%, DB 연결 수를 0.5초마다 기록."""

    def __init__(self, proc: psutil.Process):
        super().__init__(daemon=True)
        self.proc, self.stop, self.rss, self.cpu, self.conns = proc, threading.Event(), [], [], []

    def _procs(self):
        return [self.proc, *self.proc.children(recursive=True)]

    def _cpu_s(self):
        return sum(sum(p.cpu_times()[:2]) for p in self._procs())

    def run(self):
        last, t = self._cpu_s(), time.perf_counter()
        while not self.stop.wait(0.5):
            now, t2 = self._cpu_s(), time.perf_counter()
            self.cpu.append((now - last) / (t2 - t) * 100)
            last, t = now, t2
            self.rss.append(sum(p.memory_info().rss for p in self._procs()))
            self.conns.append(db_conns())


async def level(url: str, users: int, seconds: float, body_of, stt_every: float) -> dict:
    lat, errs, stt_lat = [], {}, []
    stop_at = time.perf_counter() + seconds
    limits = httpx.Limits(max_connections=users + 2, max_keepalive_connections=users + 2)
    async with httpx.AsyncClient(base_url=url, timeout=60, limits=limits) as cl:
        async def user(i: int):
            n = i
            while time.perf_counter() < stop_at:
                t0 = time.perf_counter()
                try:
                    r = await cl.post("/api/search", json=body_of(n))
                    if r.status_code != 200:
                        errs[str(r.status_code)] = errs.get(str(r.status_code), 0) + 1
                    else:
                        lat.append((time.perf_counter() - t0) * 1000)
                except Exception as e:  # 시간 초과·연결 끊김도 오류로 센다
                    errs[type(e).__name__] = errs.get(type(e).__name__, 0) + 1
                n += users

        async def stt_loop():
            while time.perf_counter() < stop_at:
                await asyncio.sleep(stt_every)
                t0 = time.perf_counter()
                r = await cl.post("/api/stt", files={"file": ("a.webm", b"x" * 2000, "audio/webm")})
                stt_lat.append(((time.perf_counter() - t0) * 1000, r.status_code))

        jobs = [user(i) for i in range(users)] + ([stt_loop()] if stt_every else [])
        await asyncio.gather(*jobs)
    lat.sort()
    n = len(lat)
    pct = lambda p: lat[min(n - 1, int(n * p))] if n else float("nan")
    return {"users": users, "ok": n, "errors": errs, "rps": n / seconds, "p50": pct(.5), "p95": pct(.95), "p99": pct(.99),
            "max": lat[-1] if n else float("nan"), "stt": stt_lat}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--mode", default="vector", choices=["bm25", "vector", "hybrid"])
    ap.add_argument("--rerank", action="store_true")
    ap.add_argument("--levels", default="1,4,16,32,64")
    ap.add_argument("--seconds", type=float, default=15)
    ap.add_argument("--stt-every", type=float, default=0)
    a = ap.parse_args()
    qs = [q["q"] for q in json.loads((HERE / "data" / "eval_questions.sample.json").read_text(encoding="utf-8"))["questions"]]
    body_of = lambda n: {"q": qs[n % len(qs)], "k": 5, "mode": a.mode, "rerank": a.rerank}
    proc = server_proc(int(a.url.rsplit(":", 1)[1].split("/")[0]))
    print(f"방식 {a.mode}{' + 리랭커' if a.rerank else ''}, 단계마다 {a.seconds:.0f}초" + (f", {a.stt_every:.0f}초마다 STT 1건" if a.stt_every else ""))
    print("| 동시 사용자 | 처리량 (건/초) | 성공 | 오류 | p50 ms | p95 ms | p99 ms | 최대 ms | 서버 CPU 평균·최대 % | 서버 RSS 최대 MB | DB CPU (코어) | DB 연결 최대 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for u in map(int, a.levels.split(",")):
        s = Sampler(proc)
        db0, t0 = db_cpu_us(), time.perf_counter()
        s.start()
        r = asyncio.run(level(a.url, u, a.seconds, body_of, a.stt_every))
        s.stop.set(); s.join()
        db_cores = (db_cpu_us() - db0) / 1e6 / (time.perf_counter() - t0)
        cpu = [c for c in s.cpu if c is not None]
        err = ", ".join(f"{k} {v}" for k, v in r["errors"].items()) or "0"
        print(f"| {u} | {r['rps']:.1f} | {r['ok']} | {err} | {r['p50']:.0f} | {r['p95']:.0f} | {r['p99']:.0f} | {r['max']:.0f} | "
              f"{statistics.mean(cpu):.0f} · {max(cpu):.0f} | {max(s.rss) / 2**20:.0f} | {db_cores:.2f} | {max(s.conns)} |", flush=True)
        if r["stt"]:
            print(f"|  | STT {len(r['stt'])}건: " + ", ".join(f"{ms:.0f}ms({code})" for ms, code in r["stt"]) + " |", flush=True)
        time.sleep(2)


if __name__ == "__main__":
    main()

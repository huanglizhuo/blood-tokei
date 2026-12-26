#!/usr/bin/env python3
"""Interleaved wall-clock benchmark: bench.py [-n RUNS] DIR... -- CMD...   ({} = DIR, else appended)"""
import resource, statistics, subprocess, sys, time

args = sys.argv[1:]
runs = 15
if args[0] == "-n":
    runs, args = int(args[1]), args[2:]
cut = args.index("--")
dirs, cmds = args[:cut], args[cut + 1:]


def once(cmd, d):
    argv = cmd.split()
    argv = [a.replace("{}", d) for a in argv] if "{}" in cmd else argv + [d]
    r0, t0 = resource.getrusage(resource.RUSAGE_CHILDREN), time.perf_counter()
    subprocess.run(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    t1, r1 = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
    return t1 - t0, r1.ru_utime - r0.ru_utime, r1.ru_stime - r0.ru_stime


for d in dirs:
    res = {c: [] for c in cmds}
    for i in range(runs + 1):
        for c in cmds if i % 2 else cmds[::-1]:
            s = once(c, d)
            if i:  # round 0 warms the page cache
                res[c].append(s)
    print(d)
    base = statistics.median(x[0] for x in res[cmds[0]])
    for c in cmds:
        w, u, s = zip(*res[c])
        m = statistics.median(w)
        print(f"  {m*1e3:8.1f} ms (min {min(w)*1e3:.1f})  user {statistics.median(u)*1e3:7.0f}  sys {statistics.median(s)*1e3:7.0f}  {base/m:5.2f}x  {c}")

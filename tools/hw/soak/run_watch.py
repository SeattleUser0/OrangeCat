#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Kerem Kilic (Ellic Studio)
"""(Round 32, BUILD.md 7.37, the owner's decisions on Q1's quiet PC) What a soak run watches the PC for, from /proc only (no subprocess):

  Watch(own_pid).start_check()   what refuses a run at its start: a suite (a lock held, a build/test process), a remote-desktop session
  Watch.start(interval=2.0)       the baseline (browsers and the idle remote-desktop daemons there now), then a scan every interval in a thread
  Watch.events                    each thing seen during the run once: kind, name, pid, cmdline head, start time (ISO), t_s, phase
  Watch.stop()
  Marker(path).claim(info) / .release()   /tmp/oc-soak-running: written atomically, refused while another live soak holds it, a stale one replaced

Every path is a parameter (proc, the lock files, Jump's state file) so the host checks run on a fake /proc.
"""
import datetime
import json
import os
import re
import threading
import time

LOCKS = ("/tmp/oc-suite.lock.1", "/tmp/oc-suite.lock.2", "/tmp/tabby-suite.lock")
JUMP_STATE = "/var/lib/jump-display/state.json"          # the jump-display watcher's: exists exactly while a Jump session is open
MARKER = "/tmp/oc-soak-running"
RD_PORTS = {3389, 7070, 5938, 20020} | set(range(5900, 5911)) | set(range(21115, 21120))
RD_NAMES = ("jumpconnect", "rustdesk", "anydesk", "teamviewer", "teamviewerd", "x11vnc", "xrdp", "xrdp-sesman", "xvnc", "krfb",
            "gnome-remote-desktop-daemon", "vncserver", "tigervncserver")
RD_IDLE = (("jumpconnect", "--service"), ("jumpconnect", "--minimized"), ("gnome-remote-desktop-daemon", None))   # daemons that run always
BROWSERS = ("chrome", "chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "firefox", "firefox-esr", "firefox-bin")
# (found on the unit, November 23, shim-ext.log) the jump-display watcher (/usr/local/lib/jump-display/watcher.py, root) runs
# `jumpconnect --sessions --json` every 8-10 s: a query, not a session. A Jump session is the watcher's state file (JUMP_STATE, written
# when it switches the display for a connection), or a jumpconnect that is neither daemon nor query and lives JUMP_MIN_AGE_S (the session of
# Nov 23 07:56: jumpconnect pid 2767522, WebRTC's AudioProcessing, ~4 minutes), or a client on a remote-desktop port (Jump's own daemons
# run as root: their sockets cannot be read; Jump's cloud sessions use WebRTC, not a listening TCP port)
JUMP_QUERY = ("--sessions", "--json", "--version", "--status", "--help", "-h", "--list", "--info")
JUMP_WATCHER = "jump-display"
JUMP_MIN_AGE_S = 5.0
# (the owner, November 23: "any outside load marks the run invalid") the CPU time (utime + stime, and cutime + cstime for children reaped
# between two scans) of every process outside the soak's tree, the kernel's threads and LOAD_IGNORE. This NUC's idle baseline (November 24,
# 04:25, a quiet minute: the desktop and the Claude sessions idle, no build): 0.36 .. 0.96 cores per 2 s, 0.45 .. 0.75 over 10 s; the
# busiest single process gnome-terminal-server at 0.22 core (0.28 at its 6 s peak), every claude process under 0.1. A minute later, with
# another session's build: cc1 processes at 1.0 core each, 2.84 cores over 10 s, localsearch-3 (GNOME's indexer, after the build's files)
# at 1.03 core. So: over LOAD_TOTAL_CORES for LOAD_TOTAL_S (twice the quiet maximum; one compile on top of the idle desktop passes it), or
# one process over LOAD_PROC_CORES for LOAD_PROC_S (nearly twice the quiet busiest; a compile, an indexer run, a browser tab at work)
LOAD_TOTAL_CORES, LOAD_TOTAL_S = 1.5, 10.0
LOAD_PROC_CORES, LOAD_PROC_S = 0.5, 6.0
LOAD_IGNORE = ("pipewire", "pipewire-pulse", "wireplumber")   # (the soak's own audio path: its captures load the audio server)
TICK = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100


INTERPRETERS = ("sh", "bash", "dash", "zsh", "python", "python3", "env", "nice")


def is_interp(b):
    return b in INTERPRETERS or (b.startswith("python3.") and b[8:].isdigit())


def script_of(args):
    """(the review of a9486c01) the program a command line runs: argv[0], or the first argument after an interpreter (sh, bash, python3 ...)
    and its options; (name, the arguments after it). `vim build.py` and `less run_tests.sh` run vim and less"""
    i = 0
    while i < len(args) and i < 6 and is_interp(os.path.basename(args[i])):
        i += 1
        while i < len(args) and (args[i].startswith("-") or re.match(r"[A-Za-z_]\w*=", args[i])):      # (options; env's VAR=value)
            i += 2 if args[i] in ("-n", "-c", "-m") and os.path.basename(args[i - 1]) == "nice" else 1
    if i >= len(args):
        return None, []
    return os.path.basename(args[i]), args[i + 1:]


def suite_name(args):
    """the suite kind a command line is, or None: make (argv[0]), run_tests.sh, ci_step.py build|test, build.py (each as the program run)"""
    if args and os.path.basename(args[0]) in ("make", "gmake"):
        return "make"
    name, rest = script_of(args)
    if name in ("make", "gmake"):
        return "make"
    if name == "run_tests.sh":
        return "run_tests.sh"
    if name == "ci_step.py" and ("build" in rest or "test" in rest):
        return "ci_step.py " + ("test" if "test" in rest else "build")
    if name == "build.py":
        return "build.py"
    return None


def rd_name(args):
    if not args:
        return None
    b = os.path.basename(args[0]).lower()
    return b if b in RD_NAMES else None


def rd_idle(name, args):
    """the daemons that run always: Jump's two; gnome-remote-desktop-daemon plain or --system (a client connected counts by its TCP connection)"""
    if name == "gnome-remote-desktop-daemon":
        return all(a == "--system" for a in args[1:])
    return any(name == n and flag in args for n, flag in RD_IDLE if flag)


def browser_name(args):
    if not args:
        return None
    b = os.path.basename(args[0])
    return b if b in BROWSERS else None


def browser_child(args):
    """a browser's own child process (chrome's --type=renderer / utility / gpu ..., firefox's -contentproc), never a launch by itself"""
    return any(a.startswith("--type=") or a == "-contentproc" for a in args[1:])


class Proc:
    """/proc, read cheaply: the pids, each one's argv, its stat (ppid, start ticks), the boot time"""
    def __init__(self, root="/proc"):
        self.root = root
        self._btime = None

    def pids(self):
        try:
            return [int(p) for p in os.listdir(self.root) if p.isdigit()]
        except OSError:
            return []

    def argv(self, pid):
        try:
            with open(f"{self.root}/{pid}/cmdline", "rb") as f:
                return [c.decode("latin-1") for c in f.read().split(b"\0") if c]
        except OSError:
            return None

    def stat(self, pid):
        """(ppid, start ticks) or None"""
        try:
            with open(f"{self.root}/{pid}/stat") as f:
                s = f.read()
            x = s[s.rindex(")") + 2:].split()
            return int(x[1]), int(x[19])
        except (OSError, ValueError, IndexError):
            return None

    def btime(self):
        if self._btime is None:
            try:
                with open(f"{self.root}/stat") as f:
                    self._btime = next(int(l.split()[1]) for l in f if l.startswith("btime "))
            except (OSError, StopIteration, ValueError):
                self._btime = 0
        return self._btime

    def start_iso(self, ticks):
        if ticks is None:
            return None
        return datetime.datetime.fromtimestamp(self.btime() + ticks / TICK).isoformat(timespec="seconds")

    def stat_cpu(self, pid):
        """(ppid, start ticks, utime + stime, cutime + cstime) or None"""
        try:
            with open(f"{self.root}/{pid}/stat") as f:
                s = f.read()
            x = s[s.rindex(")") + 2:].split()
            return int(x[1]), int(x[19]), int(x[11]) + int(x[12]), int(x[13]) + int(x[14])
        except (OSError, ValueError, IndexError):
            return None

    def cwd(self, pid):
        try:
            return os.readlink(f"{self.root}/{pid}/cwd")
        except OSError:
            return None

    def uptime(self):
        try:
            with open(f"{self.root}/uptime") as f:
                return float(f.read().split()[0])
        except (OSError, ValueError, IndexError):
            return None

    def alive(self, pid, ticks=None):
        st = self.stat(pid)
        return st is not None and (ticks is None or st[1] == ticks)

    def read(self, name):
        try:
            with open(f"{self.root}/{name}") as f:
                return f.read()
        except OSError:
            return ""


def held_locks(proc, paths=LOCKS):
    """the lock files held now: [(path, pid of the taker)] from /proc/locks by device and inode (never by taking the lock)"""
    want = {}
    for p in paths:
        try:
            s = os.stat(p)
        except OSError:
            continue
        want[(os.major(s.st_dev), os.minor(s.st_dev), s.st_ino)] = p
    if not want:
        return []
    out = []
    for line in proc.read("locks").splitlines():
        x = line.split()
        if "->" in x:                                    # (a waiter: "1: -> FLOCK ...")
            continue
        try:
            i = next(k for k, v in enumerate(x) if v.count(":") == 2)
            mj, mn, ino = x[i].split(":")
            key = (int(mj, 16), int(mn, 16), int(ino))
            pid = int(x[i - 1])
        except (StopIteration, ValueError):
            continue
        if key in want:
            out.append((want[key], pid))
    return out


def rd_connections(proc):
    """established TCP connections on a local remote-desktop port: [(port, remote)]"""
    out = []
    for f in ("net/tcp", "net/tcp6"):
        for line in proc.read(f).splitlines()[1:]:
            x = line.split()
            if len(x) < 4 or x[3] != "01":
                continue
            try:
                port = int(x[1].split(":")[1], 16)
            except (IndexError, ValueError):
                continue
            if port in RD_PORTS:
                out.append((port, x[2]))
    return out


class Watch:
    def __init__(self, own_pid=None, proc="/proc", locks=LOCKS, jump_state=JUMP_STATE, clock=time.monotonic):
        self.pid = own_pid or os.getpid()
        self.p = Proc(proc)
        self.locks, self.jump_state, self.clock = locks, jump_state, clock
        self.events, self.seen = [], set()
        self.baseline, self.checked = set(), False
        self.phase = "start"
        self.t0 = None
        self.on_event = None
        self._stop = threading.Event()
        self.th = None
        self.stopped = None
        self.scans = 0
        self.lock = threading.Lock()
        self.lock_mtimes = {}                            # (the review) each lock file's mtime at the start: suite_lock.sh's `exec 9>` truncates it on every attempt
        self.t_wall0 = None
        self.cpu_prev, self.cpu_hist, self.argv_cache = {}, [], {}
        self.load_on, self.load_episode = False, 0

    # ---- the soak's own tree (its ancestors and its descendants)
    def own_tree(self, pid, stats):
        anc, q = set(), self.pid
        while q and q not in anc:
            anc.add(q)
            q = (stats.get(q) or self.p.stat(q) or (0, 0))[0]
        q, hops = pid, 0
        while q and hops < 64:
            if q == self.pid:
                return True
            q = (stats.get(q) or self.p.stat(q) or (0, 0))[0]
            hops += 1
        return pid in anc

    def browser_ancestor(self, pid, stats):
        """True when a parent of pid (up the chain) is a browser process: its renderers and helpers are not launches"""
        q, hops = (stats.get(pid) or self.p.stat(pid) or (0, 0))[0], 0
        while q > 1 and hops < 32:
            if browser_name(self.p.argv(q) or []):
                return True
            q = (self.p.stat(q) or (0, 0))[0]
            hops += 1
        return False

    def jump_session(self, a, st):
        """a jumpconnect that is neither daemon (rd_idle) nor a query: not a query flag, not the jump-display watcher's child, alive
        JUMP_MIN_AGE_S (a younger one is looked at again at the next scan)"""
        if any(x in JUMP_QUERY for x in a[1:]):
            return False
        if JUMP_WATCHER in " ".join(self.p.argv(st[0]) or []):
            return False
        up = self.p.uptime()
        return up is None or up - st[1] / TICK >= JUMP_MIN_AGE_S

    def mtimes(self):
        out = {}
        for path in self.locks:
            try:
                out[path] = os.stat(path).st_mtime
            except OSError:
                out[path] = None
        return out

    def scan(self):
        """everything that counts now: [{kind, name, pid, cmdline, start, key}] (browsers and idle daemons: with key for the baseline)"""
        found, stats = [], {}
        for pid in self.p.pids():
            if pid == self.pid:
                continue
            a = self.p.argv(pid)
            if not a:
                continue
            kind = name = None
            s = suite_name(a)
            if s:
                kind, name = "suite", s
            elif rd_name(a):
                kind, name = "remote-desktop", rd_name(a)
            elif browser_name(a) and not browser_child(a):
                kind, name = "browser", browser_name(a)
            if not kind:
                continue
            st = self.p.stat(pid)
            if st is None:
                continue
            stats[pid] = st
            if self.own_tree(pid, stats):
                continue
            if kind == "browser" and self.browser_ancestor(pid, stats):
                continue
            idle = kind == "remote-desktop" and rd_idle(name, a)
            if kind == "remote-desktop" and name == "jumpconnect" and not idle and not self.jump_session(a, st):
                continue
            found.append({"kind": kind, "name": name, "pid": pid, "cmdline": " ".join(a)[:120], "start": self.p.start_iso(st[1]),
                          "key": (kind, pid, st[1]), "idle": idle})
        for path, pid in held_locks(self.p, self.locks):
            a = self.p.argv(pid)
            st = self.p.stat(pid)
            found.append({"kind": "lock", "name": path, "pid": pid, "cmdline": " ".join(a)[:120] if a else "(the taker has exited; the lock is held by its children)",
                          "start": self.p.start_iso(st[1]) if st else None, "key": ("lock", path, pid), "idle": False})
        if self.jump_state and os.path.exists(self.jump_state):
            try:
                since = datetime.datetime.fromtimestamp(os.stat(self.jump_state).st_mtime).isoformat(timespec="seconds")
            except OSError:
                since = None
            found.append({"kind": "remote-desktop", "name": "Jump Desktop session", "pid": None, "cmdline": f"{self.jump_state} present (jump-display: a session is open)",
                          "start": since, "key": ("jump", self.jump_state), "idle": False})
        if self.t_wall0 is not None:                     # (the review: a suite that took a lock between two scans still touched the file)
            for path, mt in self.mtimes().items():
                if mt is not None and mt > self.t_wall0 and mt != self.lock_mtimes.get(path):
                    found.append({"kind": "lock", "name": path, "pid": None,
                                  "cmdline": f"the lock file's mtime {datetime.datetime.fromtimestamp(mt).isoformat(timespec='seconds')} is after the run's start "
                                             f"(a suite took or tried its lock between two scans)",
                                  "start": datetime.datetime.fromtimestamp(mt).isoformat(timespec="seconds"), "key": ("lock-mtime", path, mt), "idle": False})
        for port, remote in rd_connections(self.p):
            found.append({"kind": "remote-desktop", "name": f"a client connected on port {port}", "pid": None, "cmdline": f"tcp established, remote {remote}",
                          "start": None, "key": ("tcp", port, remote), "idle": False})
        self.scans += 1
        return found

    def load_ignored(self, pid, stats):
        """the kernel's threads, the known idle daemons (Jump's two, the jump-display watcher and its queries), the audio server"""
        st = stats[pid]
        if pid == 2 or st[0] == 2:
            return True
        q, hops = pid, 0
        while q > 1 and hops < 16:
            key = (q, (stats.get(q) or (0, 0))[1])
            a = self.argv_cache.get(key)
            if a is None:
                a = self.argv_cache[key] = self.p.argv(q) or []
            if not a and q == pid:
                return True                              # (no cmdline: a kernel thread or a zombie)
            if any(JUMP_WATCHER in x for x in a[:3]):
                return True
            if q == pid:
                b = os.path.basename(a[0]) if a else ""
                if b in LOAD_IGNORE or (b == "jumpconnect" and rd_idle(b, a)):
                    return True
            q = (stats.get(q) or (0,))[0]
            hops += 1
        return False

    def load_scan(self):
        """the outside CPU since the last scan, judged over the windows: [found] (kind "load")"""
        now = self.clock()
        stats = {}
        for pid in self.p.pids():
            s = self.p.stat_cpu(pid)
            if s:
                stats[pid] = s
        kids = {}
        for pid, x in stats.items():
            kids.setdefault(x[0], []).append(pid)
        own, todo = set(), [self.pid]                    # (the soak and its descendants: not counted)
        while todo:
            q = todo.pop()
            if q not in own:
                own.add(q)
                todo += kids.get(q, [])
        anc, q = set(), (stats.get(self.pid) or (0,))[0]  # (its ancestors: the launching shell, the terminal, systemd --user: only what they reap counts)
        while q > 1 and q in stats and q not in anc:
            anc.add(q)
            q = stats[q][0]
        first = not self.cpu_prev
        prev, d = self.cpu_prev, {}
        # the growth of each live process's cutime + cstime (what it reaped since the last scan), less the CPU last seen of every process gone
        # since: a gone process's last-seen CPU is subtracted once, from the first live process up its last-seen ancestor chain that reaped
        # anything (its parent, or the subreaper / init it was reparented to when its parent died with it)
        dcc = {pid: x[3] - prev[pid][3] for pid, x in stats.items() if pid in prev and prev[pid][1] == x[1]}
        for g, (gpp, gstart, gc, gcc) in prev.items():
            if g in stats and stats[g][1] == gstart:
                continue
            credit, q, hops = gc + gcc, gpp, 0
            while credit > 0 and q and hops < 64:
                if q in dcc and dcc[q] > 0:
                    take = min(credit, dcc[q])
                    dcc[q] -= take
                    credit -= take
                q = prev[q][0] if q in prev else (stats[q][0] if q in stats else 0)
                hops += 1
        for pid, (pp, start, c, cc) in stats.items():
            if pid in own or self.load_ignored(pid, stats):
                continue
            if pid in prev and prev[pid][1] == start:
                dd = max(0, dcc.get(pid, 0)) + (0 if pid in anc else c - prev[pid][2])
            else:
                dd = 0 if first or pid in anc else c + cc
            if dd > 0:
                d[pid] = dd
        self.cpu_prev = stats
        if first:
            self.cpu_t = now
            return []
        dt, self.cpu_t = now - self.cpu_t, now
        self.cpu_hist.append((now, dt, d))
        keep = max(LOAD_TOTAL_S, LOAD_PROC_S) * 1.5
        self.cpu_hist = [h for h in self.cpu_hist if h[0] > now - keep]
        found = []

        def window(secs):
            hs = [h for h in self.cpu_hist if h[0] > now - secs - 1e-6]
            span = sum(h[1] for h in hs)
            per = {}
            for h in hs:
                for pid, v in h[2].items():
                    per[pid] = per.get(pid, 0) + v
            return span, per

        def top(per, span, n=5):
            out = []
            for pid, v in sorted(per.items(), key=lambda kv: -kv[1])[:n]:
                a = self.p.argv(pid) or self.argv_cache.get((pid, (stats.get(pid) or (0, 0))[1])) or []
                out.append({"pid": pid, "cmdline": " ".join(a)[:80], "cwd": self.p.cwd(pid), "cores": round(v / TICK / span, 2)})
            return out
        span, per = window(LOAD_TOTAL_S)
        if span >= 0.8 * LOAD_TOTAL_S:
            cores = sum(per.values()) / TICK / span
            if cores > LOAD_TOTAL_CORES and not self.load_on:
                self.load_on = True
                t = top(per, span)
                found.append({"kind": "load", "name": f"outside CPU {cores:.2f} cores over {span:.0f} s (line {LOAD_TOTAL_CORES})", "pid": t[0]["pid"] if t else None,
                              "cmdline": t[0]["cmdline"] if t else "", "start": None, "cores": round(cores, 2), "top": t,
                              "key": ("load-total", self.load_episode), "idle": False})
            elif cores <= LOAD_TOTAL_CORES and self.load_on:
                self.load_on, self.load_episode = False, self.load_episode + 1
        span, per = window(LOAD_PROC_S)
        if span >= 0.8 * LOAD_PROC_S:
            for pid, v in per.items():
                cores = v / TICK / span
                if cores > LOAD_PROC_CORES and pid in stats:
                    t = top({pid: v}, span, 1)[0]
                    found.append({"kind": "load", "name": f"one process at {cores:.2f} cores over {span:.0f} s (line {LOAD_PROC_CORES})", "pid": pid,
                                  "cmdline": t["cmdline"], "start": self.p.start_iso(stats[pid][1]), "cores": round(cores, 2), "top": [t],
                                  "key": ("load-proc", pid, stats[pid][1]), "idle": False})
        live = {k for h in self.cpu_hist for k in h[2]}
        self.argv_cache = {k: v for k, v in self.argv_cache.items() if k[0] in stats or k[0] in live}
        return found

    def counts(self, x):
        """what marks a run: a suite, a held lock, a remote-desktop session or a process not idle, a browser not in the baseline"""
        if x["kind"] in ("suite", "lock", "load"):
            return True
        if x["kind"] == "remote-desktop":
            return not (x["idle"] and x["key"] in self.baseline)
        return x["key"] not in self.baseline                     # (a browser: started after the run began)

    def start_check(self):
        """what refuses a run now (suites, locks, sessions; a browser open now does not); the baseline taken"""
        now = self.scan()
        self.checked = True
        self.baseline = {x["key"] for x in now if x["kind"] == "browser" or (x["kind"] == "remote-desktop" and x["idle"])}
        return [self._public(x) for x in now if x["kind"] != "browser" and self.counts(x)]

    @staticmethod
    def _public(x):
        return {k: v for k, v in x.items() if k not in ("key", "idle")}

    def poll(self):
        new = []
        for x in self.scan() + (self.load_scan() if self.t0 is not None else []):
            if not self.counts(x):
                continue
            with self.lock:                              # (the review: stop()'s last scan and the thread's never both report one thing)
                if x["key"] in self.seen:
                    continue
                self.seen.add(x["key"])
                ev = {**self._public(x), "t_s": round(self.clock() - self.t0, 1), "phase": self.phase}
                self.events.append(ev)
            new.append(ev)
        for ev in new:
            if self.on_event:
                self.on_event(ev)

    def start(self, interval=2.0):
        if not self.checked:
            self.start_check()
        self.t0 = self.clock()
        self.t_wall0 = time.time()
        self.lock_mtimes = self.mtimes()

        def run():
            while not self._stop.is_set():
                try:
                    self.poll()
                except Exception as e:                   # (a scan never stops the soak; it is recorded)
                    with self.lock:
                        self.events.append({"kind": "watch-error", "name": repr(e)[:120], "pid": None, "cmdline": "", "start": None,
                                            "t_s": round(self.clock() - self.t0, 1), "phase": self.phase})
                self._stop.wait(interval)
        self.th = threading.Thread(target=run, daemon=True, name="soak-watch")
        self.th.start()
        return self

    def stop(self):
        """the scans end (one last scan first: nothing between the last tick and the end is missed); the events that mark the run. Idempotent:
        a second call scans nothing more"""
        if self.stopped is None:
            self._stop.set()
            if self.th:
                self.th.join(timeout=5)
            try:
                if self.t0 is not None:
                    self.poll()
            except Exception:
                pass
            self.stopped = self.invalid()
        return self.stopped

    def invalid(self):
        with self.lock:
            return [e for e in self.events if e["kind"] != "watch-error"]


class Marker:
    """/tmp/oc-soak-running: one soak at a time, announced"""
    def __init__(self, path=MARKER, proc="/proc", own_pid=None):
        self.path, self.p, self.pid = path, Proc(proc), own_pid or os.getpid()
        self.held = False

    def claim(self, info):
        """write the marker (info + pid + its start ticks) atomically; SystemExit when another live soak holds it; the stale one replaced
        -> None or the stale marker's content (for the log)"""
        st = self.p.stat(self.pid)
        body = {**info, "pid": self.pid, "pid_start_ticks": st[1] if st else None}
        tmp = f"{self.path}.{self.pid}.tmp"
        with open(tmp, "w") as f:
            json.dump(body, f)
            f.flush()
            os.fsync(f.fileno())
        stale = None
        try:
            try:
                os.link(tmp, self.path)                  # (atomic, and fails when the file exists)
                self.held = True
            except FileExistsError:
                try:
                    old = json.load(open(self.path))
                except (OSError, ValueError):
                    old = {"unreadable": True}
                opid = old.get("pid")
                if isinstance(opid, int) and opid != self.pid and self.p.alive(opid, old.get("pid_start_ticks")):
                    raise SystemExit(f"qual_soak: refusing to run: another soak is running ({self.path}: label {old.get('label')}, pid {opid}, "
                                     f"started {old.get('start')}, expected end {old.get('expected_end')})")
                stale = old
                os.replace(tmp, self.path)
                self.held = True
                tmp = None
        finally:
            if tmp and os.path.exists(tmp):
                os.remove(tmp)
        self.held = True
        return stale

    def release(self):
        """removed when it is still this soak's"""
        if not self.held:
            return False
        self.held = False
        try:
            if json.load(open(self.path)).get("pid") != self.pid:
                return False
            os.remove(self.path)
            return True
        except (OSError, ValueError):
            return False

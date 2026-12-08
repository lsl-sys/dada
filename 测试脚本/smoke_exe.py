# -*- coding: utf-8 -*-
"""冒烟驱动：启动 exe → 10 秒后检查进程/DB →  kill → 打印全部证据。"""
import os, subprocess, sys, time, ctypes

EXE = os.path.abspath(sys.argv[1])
workdir = os.path.dirname(EXE)
log = os.path.join(workdir, 'smoke.log')

f = open(log, 'wb')
p = subprocess.Popen([EXE, '--minimized'], stdout=f, stderr=subprocess.STDOUT,
                     cwd=workdir)
time.sleep(10)
alive = p.poll() is None
db = os.path.join(workdir, 'data', 'keystrokes.db')
print('exe:', EXE)
print('alive after 10s:', alive, '(rc=%s)' % p.poll())
print('db exists:', os.path.exists(db), db)
f.flush()
if alive:
    p.kill()
    time.sleep(1)
f.close()
print('--- smoke.log ---')
print(open(log, 'rb').read().decode('utf-8', 'replace') or '(empty)')

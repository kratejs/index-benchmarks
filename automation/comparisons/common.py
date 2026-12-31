"""Collect complete, interleaved, single-host cohorts. Never impute a reading."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import math
import os
import platform
import subprocess
import time

HERE = Path(__file__).resolve().parent
RULES = json.loads((HERE / 'protocol.json').read_text())
ROOT = HERE.parents[1]


def checksum(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def schedule(ids, count):
    """Balanced first/last positions, alternating direction on each successive pair."""
    offsets = [0]
    for n in range(1, len(ids)):
        offsets.append((n + 1) // 2 if n % 2 else -(n // 2))
    return [[ids[(i + j) % len(ids)] for j in offsets] for i in range(count)]


def recorded_process(cmd, limit=60, cwd=None, quiet=False, env=None):
    """Use wait4 for one exact child. poll()/communicate() would reap its usage first."""
    import tempfile
    if platform.system()=='Linux':
        wrapper=Path(os.environ['MEASURE_CHILD']).resolve()
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryFile() as log:
            record=Path(tmp)/'usage.txt'
            child=subprocess.Popen([wrapper,record,*cmd],cwd=cwd,env=env,stdout=log,start_new_session=True)
            try:
                code=child.wait(timeout=limit)
            except BaseException:
                import signal
                if child.poll() is None:
                    os.killpg(child.pid,signal.SIGKILL)
                    child.wait()
                raise
            log.seek(0)
            if code:
                raise RuntimeError((cmd[0],code,log.read().decode('utf-8','replace')[-1500:]))
            time_ms,peak_kib=record.read_text().split()
            return float(time_ms),int(peak_kib)/1024,None if quiet else log.read().decode('utf-8','replace').strip()
    with tempfile.TemporaryFile() as output:
        start = time.monotonic()
        proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=output, start_new_session=True)
        import signal
        def deadline(*args):
            raise TimeoutError(str(cmd[0]))
        old = signal.signal(signal.SIGALRM, deadline)
        try:
            signal.alarm(limit)
            _, status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)
            elapsed = (time.monotonic() - start) * 1000
        except BaseException:
            if proc.returncode is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
            raise
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old)
        output.seek(0)
        text = output.read().decode('utf-8', 'replace').strip()
        if proc.returncode:
            raise RuntimeError((cmd[0], proc.returncode, text[-1500:]))
        peak = usage.ru_maxrss / (1048576 if platform.system() == 'Darwin' else 1024)
        return elapsed, peak, None if quiet else text


def machine():
    osname = platform.system()
    cpu = platform.processor()
    if osname == 'Linux':
        cpu = next(line.split(':',1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines()
                   if line.startswith('model name'))
    elif osname == 'Darwin':
        cpu = subprocess.check_output(['sysctl','-n','machdep.cpu.brand_string'],text=True).strip()
    return dict(os=osname, release=platform.release(), arch=platform.machine(), cpu=cpu,
                threads=os.cpu_count(), image=os.getenv('ImageVersion'))


def collect(group, versions, run, details, ids=None):
    spec = RULES['groups'][group]
    order = list(ids or versions)
    if set(order) != set(versions) or len(order) != len(versions):
        raise ValueError('Order must include every participant once')
    report = dict(protocol=RULES['version'], group=group, contract=spec, system=machine(),
                  run=os.getenv('GITHUB_RUN_ID'), attempt=os.getenv('GITHUB_RUN_ATTEMPT'),
                  revision=os.environ['GITHUB_SHA'], started=datetime.now(timezone.utc).isoformat(),
                  versions=versions, details=details, order=order, warmup=[], trials=[])
    for n, block in enumerate([order] + schedule(order, spec['rounds'])):
        for position, tool in enumerate(block, 1):
            metrics, checks = run(tool, n)
            if set(metrics) != set(spec['metrics']) or any(
                type(v) not in (float,int) or not math.isfinite(v) or v <= 0 for v in metrics.values()
            ) or not checks:
                raise ValueError((tool, metrics, checks))
            row = dict(tool=tool, block=n, position=position, metrics=metrics, checks=checks)
            report['trials' if n else 'warmup'].append(row)
        print(group, 'block', n, 'checked', len(order), flush=True)
    if 'peak_rss_mib' in spec['metrics'] and len({t['metrics']['peak_rss_mib'] for t in report['trials']})<2:
        raise ValueError('Unexpectedly identical peak RSS for the entire group')
    report['ended'] = datetime.now(timezone.utc).isoformat()
    dest = Path(os.environ['OUT'])
    dest.mkdir(parents=True,exist_ok=True)
    (dest / (group+'.json')).write_text(json.dumps(report, indent=2)+'\n')

"""Fresh-process diagnostics. All hosts run the same portable JS and must print the oracle result."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import tarfile
import tempfile
import time
import urllib.request

# Linux x64 runtime releases from the public npm registry. Verify before extracting one binary.
HOSTS = {
    "bun": ("@oven/bun-linux-x64","1.5.0","D42dKQKqEJGGJ7ECSHkF8BV2M/nTP6ZJPr1p1ph3LHo79R4WPicLRDewd9O7yLRnExExNmr033YebWE8INHAPg=="),
    "deno": ("@deno/linux-x64-glibc","2.9.10","Tb1+MxuGrPT3T7E+tiG0C9W/hbgakzvbkJHI9xPEWlmafODo8S+3FSHxpAQcrXG67/MCpTpB2TR6Lye1xT9S/w==")
}
TOOLS = ("node","opon","deno","bun")
FIXTURES = {
    "launch": ("console.log(42);",42),
    "json": (Path(__file__).with_name("engine.js").read_text(),sum(i*13 % 997 for i in range(0,25000,7))),
    "search": ("""let hits = 0;
for (let i=0; i<15000; i++) {
  const text = "section/" + (i%127) + "/guide/" + i;
  if (text.indexOf("/7") >= 0) hits++;
}
console.log(hits);""",sum("/7" in f"section/{i%127}/guide/{i}" for i in range(15000))),
    "sort": ("""const rows = [];
for (let i=0; i<8000; i++) rows.push(i*7919 % 10007);
rows.sort((a,b)=>a-b);
let total=0;
for (let j=0; j<rows.length; j++) total += (j+1) * rows[j];
console.log(total);""",sum(i*v for i,v in enumerate(sorted(j*7919%10007 for j in range(8000)),1)))
}


def binary(folder,name,hosts=HOSTS):
    package,version,pin=hosts[name]
    executable=name+'.exe' if os.name=='nt' else name
    url=f"https://registry.npmjs.org/{package}/-/{package.split('/')[-1]}-{version}.tgz"
    with urllib.request.urlopen(url,timeout=60) as r:
        raw=r.read(200000000)
    if hashlib.sha512(raw).digest()!=base64.b64decode(pin):
        raise ValueError("Runtime integrity")
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as archive:
        member,=[f for f in archive if f.isfile() and f.name in ("package/"+executable,"package/bin/"+executable)]
        target=folder/executable
        target.write_bytes(archive.extractfile(member).read())
        target.chmod(0o700)
        return str(target)


def schedule():
    # Four Williams orders balance position and immediate predecessor.
    return [[TOOLS[(j+i)%4] for j in (0,1,3,2)] for i in range(4)]*2


def validate(report):
    if report["ranked"] is not False or set(report["tasks"])!=set(FIXTURES):
        raise ValueError("Incomplete fixture set")
    for task,(code,expected) in FIXTURES.items():
        info=report["tasks"][task]
        if info["sha256"]!=hashlib.sha256(code.encode()).hexdigest():
            raise ValueError("Source changed")
        observations=info["observations"]
        if [(r["block"],r["host"]) for r in observations]!=[(i,k) for i,o in enumerate(schedule(),1) for k in o]:
            raise ValueError("Unbalanced observations")
        if any(r["stdout"]!=str(expected) or r["process_ms"]<=0 for r in observations):
            raise ValueError("Incorrect output or clock")


def main(folder):
    commands={"node":["node"], "opon":["opon/target/release/opon"],
              "bun":[binary(folder,"bun"),"run"], "deno":[binary(folder,"deno"),"run","--no-prompt","--no-config"]}
    report=dict(ranked=False, image=os.getenv("ImageVersion"),architecture=platform.machine(),
                revision=os.getenv("GITHUB_SHA"), platform=platform.platform(),tasks={},
                versions={"node":subprocess.check_output(["node","-v"],text=True).strip(),
                          "opon":subprocess.check_output(["git","-C","opon","rev-parse","HEAD"],text=True).strip(),
                          **{name:settings[1] for name,settings in HOSTS.items()}})
    for task,(code,expected) in FIXTURES.items():
        script=folder/(task+".js")
        script.write_text(code)
        rows=[]
        for block,order in enumerate(schedule(),1):
            for host in order:
                start=time.perf_counter_ns()
                proc=subprocess.run([*commands[host],script],text=True,capture_output=True,timeout=30)
                elapsed=(time.perf_counter_ns()-start)/1e6
                if proc.returncode or proc.stdout.strip()!=str(expected):
                    raise ValueError((task,host,proc.returncode,proc.stdout[:120],proc.stderr[:380]))
                rows.append(dict(host=host,block=block,process_ms=elapsed,stdout=proc.stdout.strip()))
        report["tasks"][task]=dict(observations=rows,sha256=hashlib.sha256(code.encode()).hexdigest())
        print(task,len(rows),"outputs verified",flush=True)
    validate(report)
    Path("cli-matrix.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        main(Path(tmp))

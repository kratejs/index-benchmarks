"""Two fresh local application roots for these integration checks. Apps cannot use external services."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent
node = shutil.which("node")
deno = Path(os.environ["DENO_BIN"]).resolve()
destination = Path(os.environ["CHECKS_OUT"]).resolve()
checks = [
    dict(
        id="hono",
        name="Response caching",
        version="5.0.7 · Deno 2.9.10",
        scenario="Use Deno’s local Cache API. Read a route twice, then change the key and inspect the handler count.",
        expected="red1, red1, blue2",
    ),
    dict(
        id="fastify",
        name="Next.js integration",
        version="5.12.10 · @fastify/nextjs 11.0.1 · Next.js 13.5.11",
        scenario="Build a Pages Router application and render a query value from getServerSideProps through Fastify’s Next.js adapter.",
        expected="200 GreenCedar",
    ),
    dict(
        id="fastify",
        name="DynamoDB caching",
        version="5.12.10 · @blastorg/fastify-aws-dynamodb-cache 3.0.1 · Dynalite 4.0.0",
        scenario="Use the Dynalite loopback emulator. Repeat a cached path, request another path and inspect the first stored item.",
        expected="Pine1, Pine1, Oak2, stored",
    ),
]


def run(directory, env, args):
    p = subprocess.run(
        args,
        cwd=directory,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=90,
        text=True,
    )
    if p.returncode:
        print("Failed", args[-1], p.stderr[-700:])
        return "exit " + str(p.returncode)
    return p.stdout.strip().splitlines()[-1] if p.stdout.strip() else "no output"


for row in checks:
    row.update(track="server", actual=[])
for i in range(2):
    with tempfile.TemporaryDirectory(dir=root) as folder:
        d = Path(folder)
        (d / "node_modules").symlink_to(root / "node_modules", target_is_directory=True)
        for f in [
            "route.cjs",
            "next.config.js",
            "cache.mjs",
            "db.cjs",
            "net.cjs",
            "package.json",
            "package-lock.json",
        ]:
            shutil.copy(root / f, d / f)
        shutil.copytree(root / "pages", d / "pages")
        base = {
            "PATH": str(Path(node).parent) + os.pathsep + os.defpath,
            "HOME": folder,
            "TMPDIR": folder,
            "LANG": "C",
            "TZ": "UTC",
            "DENO_NO_UPDATE_CHECK": "1",
            "DENO_DIR": str(d / "deno"),
        }
        checks[0]["actual"].append(
            run(
                d,
                base,
                [
                    deno,
                    "run",
                    "--no-npm",
                    "--no-config",
                    "--no-prompt",
                    "--cached-only",
                    "--no-remote",
                    "cache.mjs",
                ],
            )
        )
        env = {
            **base,
            "NODE_ENV": "production",
            "NEXT_TELEMETRY_DISABLED": "1",
            "NODE_OPTIONS": "--require=./net.cjs",
            "CI": "1",
        }
        build = run(d, env, [node, "node_modules/next/dist/bin/next", "build", "--no-lint"])
        checks[1]["actual"].append(
            "build " + build if build.startswith("exit ") else run(d, env, [node, "route.cjs"])
        )
        db = {
            **env,
            "AWS_ACCESS_KEY_ID": "demo",
            "AWS_SECRET_ACCESS_KEY": "demo",
            "AWS_EC2_METADATA_DISABLED": "true",
        }
        checks[2]["actual"].append(run(d, db, [node, "db.cjs"]))
for row in checks:
    print(row["name"], row["actual"])
destination.write_text(json.dumps(checks, indent=2, ensure_ascii=False) + "\n")

"""Use the vendor Python debugger over a private pseudo-terminal, without a TCP listener."""

import os
import pty
import select
import subprocess
import sys
import time
import tty
from pathlib import Path

src = Path(sys.argv[1])
sys.path.insert(0, str(src / "jerry-debugger"))
from jerry_client_main import JerryDebugger
from jerry_client_rawpacket import RawPacket

master, slave = pty.openpty()
tty.setraw(slave)


class Port:
    def ready(self):
        return bool(select.select([master], [], [], 0)[0])

    def connect(self):
        time.sleep(0.2)
        self.send_data(b"c")

    def send_data(self, data):
        return os.write(master, data)

    def receive_data(self, max_size=1024):
        if not select.select([master], [], [], 3)[0]:
            raise RuntimeError("No serial response")
        return os.read(master, max_size)

    def close(self):
        pass


path = Path("source.js")
path.write_text("print(6*7);")
proc = subprocess.Popen(
    [
        src / "build/bin/jerry",
        "--start-debug-server",
        "--debug-channel",
        "rawpacket",
        "--debug-protocol",
        "serial",
        "--serial-config",
        os.ttyname(slave) + ",115200,8,N,1",
        path,
    ],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
)
try:
    dbg = JerryDebugger(RawPacket(Port()))
    dbg.non_interactive = True
    print("version=" + str(dbg.version))
    seen = False
    until = time.monotonic() + 4
    while time.monotonic() < until and proc.poll() is None:
        result = dbg.process_messages()
        if result.get_type() == result.PROMPT:
            if not seen:
                dbg.eval("6*7")
                seen = True
            else:
                dbg.do_continue()
        elif result.get_type() == result.TEXT:
            text = result.get_text().strip()
            if text == "42":
                print("evaluated=42")
        elif result.get_type() == result.END:
            break
        time.sleep(0.01)
finally:
    if proc.poll() is None:
        try:
            proc.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=1)
    output, errors = proc.communicate()
    if errors:
        print(errors[:230], file=sys.stderr)
    print("output=" + output.strip())
    os.close(slave)
    os.close(master)

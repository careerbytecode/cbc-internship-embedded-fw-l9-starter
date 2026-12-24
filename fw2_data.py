"""Practice device of the Embedded Systems & Firmware internship, Level 2 Explorer (CareerByteCode). You write Arduino
sketches (.ino); they run unchanged on https://wokwi.com (free, in the browser, no board needed) and on a real Arduino Uno.
This small Python helper (plain Python 3) writes your set's data, compiles your sketch with arduino_sim2.h (a stand-in for
the board) using the free g++ compiler, runs it in virtual time and checks what it did. g++ is ready in Codespaces and Colab.
Every set (1-20) is its own client: a cold room logger with an I2C sensor, a drain flow meter, a button and a serial line."""
import os, random, shutil, subprocess, sys

CLIENTS = ["Fresh Mart", "Green Valley Dairy", "Sri Pharma", "Ice Cool Creams", "Farm Fresh Veg", "City Hospital Store",
           "Sweet Spot Bakery", "Blue Ocean Fish", "Herbal Care", "Royal Flowers", "Spice Route", "Daily Milk Co",
           "Fit Foods", "Kumar Meats", "Fruit Basket", "Cold Chain Labs", "Choco Craft", "Vaccine Hub", "Juice Junction", "Seed Bank"]
CITIES = ["Chennai", "Madurai", "Bengaluru", "Coimbatore", "Pune", "Hyderabad", "Kochi", "Mumbai", "Delhi", "Jaipur",
          "Lucknow", "Kolkata", "Ahmedabad", "Mysuru", "Trichy", "Chandigarh", "Indore", "Goa", "Vizag", "Puducherry"]
SECONDS = 60


def shop(s):
    s = max(1, min(20, int(s)))
    return {"set": s, "biz": CLIENTS[s - 1], "city": CITIES[s - 1], "kind": "cold room that needs a data logger"}


def flow(s, seconds=SECONDS):
    """Drain flow meter pulses per second, second by second (0 to 20)."""
    r = random.Random(8100 + int(s)); out = []
    for k in range(seconds):
        out.append(0 if (k // 10) % 3 == 2 else r.randint(4, 20))
    return out


def samples(s, seconds=SECONDS):
    """Rows every 10 ms: t_ms, A0 (temperature 0-1023), A1 (light), D2 (flow meter pulse, 1 = pulse), D3 (button, 1 = pressed)."""
    r = random.Random(8200 + int(s)); n = seconds * 100; rows = []; f = flow(s, seconds)
    press = {1500 + 700 * k for k in range(4)}
    for i in range(n):
        sec, slot = divmod(i, 100)
        pulses = f[sec]
        gap = 100 // pulses if pulses else 0                         # each pulse is one 10 ms row, spread over the second
        d2 = 1 if pulses and slot % gap == 0 and slot // gap < pulses else 0
        d3 = 1 if any(p <= i < p + 30 for p in press) else 0
        a0 = 300 + int(80 * ((i / n) * 2 if i < n / 2 else (1 - i / n) * 2)) + r.randint(-3, 3)
        rows.append((i * 10, a0, 500 + r.randint(-20, 20), d2, d3))
    return rows


def pulses_per_second(s, seconds=SECONDS):
    rows = samples(s, seconds); out = [0] * seconds
    for i in range(1, len(rows)):
        if rows[i][3] == 1 and rows[i - 1][3] == 0:
            out[rows[i][0] // 1000] += 1
    if rows and rows[0][3] == 1:
        out[0] += 1
    return out


def i2c_rows(s, seconds=SECONDS):
    """The I2C sensor, one reading a second: raw temperature and humidity (16 bit) and whether the wire garbled the CRC."""
    seconds = max(seconds, 60); r = random.Random(8300 + int(s)); out = []; bad = set(r.sample(range(5, 60), 4))
    for k in range(seconds):
        c10 = 40 + int(30 * k / seconds) + r.randint(-2, 2)          # 4.0 to 7.0 C in tenths
        rh10 = 600 + r.randint(-40, 40)
        raw_t = round((c10 / 10 + 45) * 65535 / 175); raw_h = round(rh10 / 10 * 65535 / 100)
        out.append((k * 1000, raw_t, raw_h, 1 if k in bad else 0))
    return out


def c10_of(raw_t):
    """What the sketch must compute: tenths of a degree C, rounded down, whole numbers only (-450 + 1750 * raw / 65535)."""
    return -450 + (1750 * raw_t) // 65535


def rh10_of(raw_h):
    return (1000 * raw_h) // 65535


def crc8(data):
    c = 0xFF
    for b in data:
        c ^= b
        for _ in range(8):
            c = ((c << 1) ^ 0x31) & 0xFF if c & 0x80 else (c << 1) & 0xFF
    return c


def write_data(s, seconds=SECONDS, uart=None):
    os.makedirs("data", exist_ok=True)
    with open("data/sensor.csv", "w", encoding="utf-8") as f:
        f.write("t_ms,A0,A1,D2,D3\n"); f.write("\n".join(",".join(map(str, row)) for row in samples(s, seconds)) + "\n")
    with open("data/i2c.csv", "w", encoding="utf-8") as f:
        f.write("t_ms,raw_t,raw_h,bad\n"); f.write("\n".join(",".join(map(str, row)) for row in i2c_rows(s, seconds)) + "\n")
    with open("data/uart.txt", "w", encoding="utf-8") as f:
        f.write("".join(f"{t} {line}\n" for t, line in (uart or [])))
    if os.path.exists("data/eeprom.bin"):
        os.remove("data/eeprom.bin")
    return "data/sensor.csv"


def run(sketch, seconds=SECONDS, extra=(), timeout=120, keep_eeprom=False):
    """Compile a sketch with arduino_sim2.h and run it for `seconds` of virtual time. Returns (serial lines, events).
    An event is a tuple: ('pin', pin, 'HIGH'|'LOW'|'TONE', t), ('pwm', pin, value, t), ('tx', byte, t), ('reset', t)."""
    if not shutil.which("g++"):
        sys.exit("No g++ found: use GitHub Codespaces or Colab (both have it), or install build-essential / MinGW.")
    here = os.path.dirname(os.path.abspath(__file__))
    inc = os.path.join("build", "inc"); os.makedirs(os.path.join(inc, "avr"), exist_ok=True)
    for h in ("Wire.h", "EEPROM.h", "Arduino.h", "avr/wdt.h"):     # the real headers live in arduino_sim2.h on the laptop
        open(os.path.join(inc, h), "w").close()
    exe = os.path.join("build", os.path.basename(os.path.dirname(os.path.abspath(sketch))) or "sketch")
    flags = ["-I", inc, "-I", os.path.dirname(os.path.abspath(sketch))] + [a for e in extra for a in ("-I", e)]
    c = subprocess.run(["g++", "-std=c++17", "-O1", "-w", "-x", "c++", "-include", os.path.join(here, "arduino_sim2.h")] + flags + [sketch, "-o", exe], capture_output=True, text=True)
    if c.returncode != 0:
        print(c.stderr.strip()[:3000]); sys.exit("Fix the compile error above (same line on Wokwi), then run again.")
    if not keep_eeprom and os.path.exists("data/eeprom.bin"):
        os.remove("data/eeprom.bin")
    p = subprocess.run([exe, str(seconds * 1000), "data/sensor.csv"], capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        print(p.stdout[-2000:]); sys.exit(f"The sketch crashed (exit {p.returncode}).")
    serial, ev = [], []
    for l in p.stdout.splitlines():
        a = l.split()
        if l.startswith("#pin "):
            ev.append(("pin", int(a[1]), a[2], int(a[-1][1:])))
        elif l.startswith("#pwm "):
            ev.append(("pwm", int(a[1]), int(a[2]), int(a[-1][1:])))
        elif l.startswith("#tx "):
            ev.append(("tx", int(a[1], 16), int(a[-1][1:])))
        elif l.startswith("#reset "):
            ev.append(("reset", int(a[-1][1:])))
        elif l.startswith("#eeprom_writes "):
            ev.append(("eeprom_writes", int(a[1])))
        else:
            serial.append(l)
    return serial, ev


def cpp(source, args=(), timeout=60):
    """Compile and run a plain C++ test file (no board), for the laptop unit tests. Returns its output lines."""
    if not shutil.which("g++"):
        sys.exit("No g++ found: use GitHub Codespaces or Colab (both have it), or install build-essential / MinGW.")
    os.makedirs("build", exist_ok=True); exe = os.path.join("build", "tests")
    c = subprocess.run(["g++", "-std=c++17", "-O1", "-w", source, "-o", exe], capture_output=True, text=True)
    if c.returncode != 0:
        print(c.stderr.strip()[:3000]); sys.exit("Fix the compile error above, then run again.")
    return subprocess.run([exe] + [str(a) for a in args], capture_output=True, text=True, timeout=timeout).stdout.splitlines()


def kv(lines):
    """key=value lines from your sketch, as a dict (other lines are printed as they are)."""
    out = {}
    for l in lines:
        if "=" in l and not l.startswith(" "):
            k, v = l.split("=", 1); out[k.strip()] = v.strip()
        else:
            print(l)
    return out


def check(got, want):
    ok = 0
    for k, w in want.items():
        g = got.get(k); good = str(g) == str(w); ok += good
        print(f"  {'OK  ' if good else 'FIX '} {k} = {g}" + ("" if good else f"   (expected {w})"))
    return ok

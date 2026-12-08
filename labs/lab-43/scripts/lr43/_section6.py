import re
from pathlib import Path

p = Path(__file__).resolve().parents[2] / "deploy" / "nginx" / "cloudapp.https.conf"
t = p.read_text(encoding="utf-8")
t2 = re.sub(r"[ \t]*allow [^;]+;[^\n]*\n", "", t)
segment = t2.split("location = /lr43-access-check")[1].split("location / {")[0]
assert "allow " not in segment, "остался allow!"
p.write_text(t2, encoding="utf-8")
print("deny-only variant applied (all allow removed)")

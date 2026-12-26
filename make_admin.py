import sys
from backend import core
core.init()
if len(sys.argv) != 2: sys.exit("Usage: python make_admin.py your@email.com")
with core.db() as c:
    n = c.execute("UPDATE users SET role='admin' WHERE email=?", (sys.argv[1].lower(),)).rowcount
print("Updated" if n else "No account found. Sign up first.")

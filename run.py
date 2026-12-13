"""WealthWave agent launcher. The repo is public, so the agent's code, content bank, briefs, state and images are kept
encrypted in vault/ (VAULT_KEY secret). They are unlocked only inside the GitHub Actions run, the agent's own output goes
to an encrypted log, and the readable copies never get committed. Public run logs show only a one-line summary."""
import base64, contextlib, datetime, glob, hashlib, io, os, runpy, sys, traceback
from cryptography.fernet import Fernet

# The vault key comes from the repo's existing UPLOAD_POST_API_KEY secret (never printed or stored anywhere).
# If that key is ever regenerated, the vault must be re-locked with the new one before the old secret is replaced.
_seed = os.environ.get("VAULT_KEY") or ("wealthwave-vault:" + os.environ["UPLOAD_POST_API_KEY"].strip())
F = Fernet(base64.urlsafe_b64encode(hashlib.sha256(_seed.encode()).digest()))
V = "vault"
KEEP = {"run.py", "README.md", "requirements.txt", ".gitignore"}


def unlock():
    for p in glob.glob(f"{V}/**/*.enc", recursive=True):
        out = p[len(V) + 1:-4]
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        open(out, "wb").write(F.decrypt(open(p, "rb").read()))


def readable_files():
    out = []
    for p in glob.glob("**/*", recursive=True):
        if os.path.isdir(p) or p.startswith((V + "/", ".github/", "fonts/", "__pycache__", "output/")):
            continue
        if p in KEEP or "__pycache__" in p or p.startswith("output"):
            continue
        out.append(p)
    return out


def lock():
    """Encrypt every readable file into vault/ (only rewriting ones that changed), then delete the readable copy."""
    for f in readable_files():
        data, enc = open(f, "rb").read(), f"{V}/{f}.enc"
        same = False
        if os.path.exists(enc):
            try:
                same = F.decrypt(open(enc, "rb").read()) == data
            except Exception:
                pass
        if not same:
            os.makedirs(os.path.dirname(enc), exist_ok=True)
            open(enc, "wb").write(F.encrypt(data))
        os.remove(f)


mode = sys.argv[1] if len(sys.argv) > 1 else "run"
if mode in ("save", "lock"):
    lock()
    print("Progress encrypted.")
    sys.exit(0)
unlock()
out, code = io.StringIO(), 0
with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
    try:
        runpy.run_path("schedule_week.py", run_name="__main__")
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (1 if e.code else 0)
    except Exception:
        traceback.print_exc()
        code = 1
os.makedirs("logs", exist_ok=True)
open(f"logs/{datetime.datetime.utcnow():%Y-%m-%d-%H%M}.log", "w").write(out.getvalue())
for old in sorted(glob.glob(f"{V}/logs/*.log.enc"))[:-30]:
    os.remove(old)
print(f"Run finished ({'ok' if code == 0 else 'problem, exit ' + str(code)}). Details are in the encrypted log.")
sys.exit(code)

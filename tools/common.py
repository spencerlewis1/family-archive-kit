"""Shared helpers for the kit's tools. Only the Python standard library is needed."""
import json, os, re, ssl, sys


def setup_output():
    """Names such as Łukasz or Ångström must never crash a tool on an older Windows console."""
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def kit_command():
    """How the person's computer runs Python, for messages the assistant will copy."""
    return "py -3" if os.name == "nt" else "python3"


def read_json(path):
    """Read JSON that may have been saved by Notepad (a byte-order mark) or pasted from a chat (``` fences)."""
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    m = re.match(r"^\s*```[a-zA-Z]*\s*\n(.*?)\n\s*```\s*$", text, re.S)
    return json.loads(m.group(1) if m else text)


def write_text(path, text):
    """Write a whole file or nothing, so an interrupted run never leaves half an archive behind."""
    tmp = path + ".part"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


def write_json(path, obj):
    write_text(path, json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def parse_args(argv, flags=(), values=()):
    """Tiny argument reader: returns (positional, set of flags, {option: value}). Unknown options stop the tool."""
    pos, on, val, i = [], set(), {}, 0
    while i < len(argv):
        a = argv[i]
        if a in values:
            if i + 1 >= len(argv) or argv[i + 1].startswith("--"):
                raise SystemExit("%s needs a value after it." % a)
            val[a] = argv[i + 1]
            i += 1
        elif a in flags:
            on.add(a)
        elif a.startswith("--"):
            raise SystemExit("Unknown option %s. Known options: %s" % (a, ", ".join(tuple(flags) + tuple(values)) or "none"))
        else:
            pos.append(a)
        i += 1
    return pos, on, val


def ssl_context():
    """Python from python.org on a Mac ships without certificates; use the system's own list when that happens."""
    ctx = ssl.create_default_context()
    try:
        if not ctx.cert_store_stats().get("x509_ca"):
            for f in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
                if os.path.isfile(f):
                    ctx.load_verify_locations(f)
                    break
    except Exception:
        pass
    return ctx

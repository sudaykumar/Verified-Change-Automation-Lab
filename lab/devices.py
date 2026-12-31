"""Simulated network devices (e.g. load balancers) in HA pairs.
Each device has running state: software version, boot location, configuration objects and a bound
certificate served over TLS. Commands return 'ok' exactly like many device APIs do, even when the
running state does not end up as intended (that is what the faults model)."""
import hashlib, json, os, socket, ssl, threading, time

class Device:
    def __init__(self, name, port, statedir, default_cert):
        self.name, self.port = name, port
        self.path = os.path.join(statedir, f"{name}.json"); self.default = default_cert; self._ctx = {}
        self._lock = threading.RLock()                      # serialize state access (file replace is not atomic on all filesystems)
        self.write({"version": "15.1.0", "boot": "HD1.1", "objects": {"dg_allowlist": True}, "config": {}, "certs": {}, "bound": None})
    def read(self):
        with self._lock:
            with open(self.path) as f: return json.load(f)
    def write(self, st):
        with self._lock:
            tmp = f"{self.path}.{threading.get_ident()}.tmp"
            with open(tmp, "w") as f: json.dump(st, f)
            os.replace(tmp, self.path)
    def config_hash(self, st=None):
        st = st or self.read(); return hashlib.sha256(json.dumps(st["config"], sort_keys=True).encode()).hexdigest()[:16]
    # ---------- TLS serving of the bound certificate ----------
    def _context(self):
        st = self.read(); b = st.get("bound"); crt, key = st["certs"].get(b, self.default) if b else self.default
        if (crt, key) not in self._ctx:
            c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain(crt, key); self._ctx[(crt, key)] = c
        return self._ctx[(crt, key)]
    def serve(self):
        s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(("127.0.0.1", self.port)); s.listen(16)
        while True:
            conn, _ = s.accept()
            try:
                with self._context().wrap_socket(conn, server_side=True) as t: t.recv(1)
            except Exception: pass
            finally:
                try: conn.close()
                except Exception: pass

def start(devs):
    for d in devs: threading.Thread(target=d.serve, daemon=True).start()

def delayed(fn, seconds):
    """Run fn after a delay in the background (models HA config-sync overwriting a change)."""
    def _r(): time.sleep(seconds); fn()
    threading.Thread(target=_r, daemon=True).start()

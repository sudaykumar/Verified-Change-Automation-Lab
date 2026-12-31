"""Endpoint verification: fingerprint of the certificate actually presented to a client."""
import hashlib, socket, ssl
def served_fingerprint(port, sni="lab.test", host="127.0.0.1", timeout=3.0):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    with socket.create_connection((host, port), timeout=timeout) as s:
        with ctx.wrap_socket(s, server_hostname=sni) as t:
            der = t.getpeercert(binary_form=True)
            t.send(b"x")
    return hashlib.sha256(der).hexdigest()

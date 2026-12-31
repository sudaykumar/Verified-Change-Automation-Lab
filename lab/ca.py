"""Minimal private test CA (stands in for an ACME CA in the lab). EC P-256 for speed."""
import datetime, hashlib, os
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

def _name(cn): return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])

class TestCA:
    def __init__(self, workdir):
        self.dir = workdir; os.makedirs(workdir, exist_ok=True)
        self.key = ec.generate_private_key(ec.SECP256R1())
        now = datetime.datetime.now(datetime.timezone.utc)
        self.cert = (x509.CertificateBuilder().subject_name(_name("Lab Test Root CA"))
            .issuer_name(_name("Lab Test Root CA")).public_key(self.key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(minutes=5))
            .not_valid_after(now + datetime.timedelta(days=30))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .sign(self.key, hashes.SHA256()))
        self.n = 0

    def issue(self, sans, validity_days=47):
        """Issue a leaf certificate; returns (cert_path, key_path, sha256_fingerprint_hex)."""
        self.n += 1
        key = ec.generate_private_key(ec.SECP256R1())
        now = datetime.datetime.now(datetime.timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(_name(sans[0]))
            .issuer_name(self.cert.subject).public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(minutes=1))
            .not_valid_after(now + datetime.timedelta(days=validity_days))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(s) for s in sans]), critical=False)
            .sign(self.key, hashes.SHA256()))
        der = cert.public_bytes(serialization.Encoding.DER)
        fp = hashlib.sha256(der).hexdigest()
        cp = os.path.join(self.dir, f"{fp[:16]}.crt"); kp = os.path.join(self.dir, f"{fp[:16]}.key")
        with open(cp, "wb") as f: f.write(cert.public_bytes(serialization.Encoding.PEM))
        with open(kp, "wb") as f:
            f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        return cp, kp, fp

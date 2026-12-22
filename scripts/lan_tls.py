"""Issue Deck Scout certificates using the Mac's bundled OpenSSL command."""

import os
import secrets
import ssl
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from app.lan import LOCAL_HOSTNAME

LEAF_DAYS = 90
CA_DAYS = 5 * 365
OPENSSL = "/usr/bin/openssl"


def openssl(*args):
    result = subprocess.run([OPENSSL, *map(str, args)], capture_output=True, text=True, check=False)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "OpenSSL failed.")
    return result.stdout.strip()


def ensure_ca(directory: Path) -> Path:
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    ca = directory / "ca"
    if ca.exists():
        return ca
    with TemporaryDirectory(dir=directory) as tmp:
        staging = Path(tmp) / "ca"
        staging.mkdir(mode=0o700)
        openssl(
            "req",
            "-new",
            "-x509",
            "-newkey",
            "rsa:3072",
            "-nodes",
            "-sha256",
            "-days",
            CA_DAYS,
            "-subj",
            "/CN=Deck Scout Home LAN CA",
            "-addext",
            "basicConstraints=critical,CA:TRUE,pathlen:0",
            "-addext",
            "keyUsage=critical,keyCertSign,cRLSign",
            "-addext",
            "subjectKeyIdentifier=hash",
            "-keyout",
            staging / "ca.key",
            "-out",
            staging / "ca.pem",
        )
        (staging / "ca.key").chmod(0o600)
        openssl(
            "x509",
            "-in",
            staging / "ca.pem",
            "-outform",
            "DER",
            "-out",
            staging / "Deck-Scout-Home-CA.cer",
        )
        staging.rename(ca)
    return ca


def issue_leaf(directory: Path, hostname: str) -> Path:
    if not LOCAL_HOSTNAME.fullmatch(hostname):
        raise ValueError("Use the Mac's Bonjour .local hostname.")
    ca = ensure_ca(directory)
    try:
        openssl("x509", "-in", ca / "ca.pem", "-checkend", LEAF_DAYS * 86400, "-noout")
    except RuntimeError as exc:
        raise RuntimeError(
            "The LAN CA expires too soon. Rotate the CA and re-trust it on devices."
        ) from exc
    serial = secrets.token_hex(16)
    leaf = directory / f"leaf-{serial}"
    with TemporaryDirectory(dir=directory) as tmp:
        work = Path(tmp)
        staging = work / "leaf"
        staging.mkdir(mode=0o700)
        config = work / "server.ext"
        config.write_text(
            f"subjectAltName=DNS:{hostname}\n"
            "basicConstraints=critical,CA:FALSE\n"
            "keyUsage=critical,digitalSignature,keyEncipherment\n"
            "extendedKeyUsage=serverAuth\n"
            "subjectKeyIdentifier=hash\n"
            "authorityKeyIdentifier=keyid:always\n"
        )
        openssl(
            "req",
            "-new",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-sha256",
            "-subj",
            f"/CN={hostname}",
            "-keyout",
            staging / "server.key",
            "-out",
            work / "server.csr",
        )
        (staging / "server.key").chmod(0o600)
        openssl(
            "x509",
            "-req",
            "-in",
            work / "server.csr",
            "-CA",
            ca / "ca.pem",
            "-CAkey",
            ca / "ca.key",
            "-set_serial",
            f"0x{serial}",
            "-days",
            LEAF_DAYS,
            "-sha256",
            "-extfile",
            config,
            "-out",
            staging / "server.pem",
        )
        openssl(
            "verify",
            "-x509_strict",
            "-purpose",
            "sslserver",
            "-CAfile",
            ca / "ca.pem",
            staging / "server.pem",
        )
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(staging / "server.pem", staging / "server.key")
        staging.rename(leaf)
    return leaf


def activate_leaf(directory: Path, leaf: Path) -> None:
    with TemporaryDirectory(dir=directory) as tmp:
        pointer = Path(tmp) / "current"
        pointer.symlink_to(leaf.name, target_is_directory=True)
        os.replace(pointer, directory / "current")

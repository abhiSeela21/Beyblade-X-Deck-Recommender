import socket
import ssl
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from scripts.lan_tls import OPENSSL, activate_leaf, ensure_ca, issue_leaf


@pytest.mark.skipif(not Path(OPENSSL).is_file(), reason="Requires the Mac OpenSSL CLI.")
def test_renewal_reuses_trust_anchor_and_verifies_hostname(tmp_path):
    ca = ensure_ca(tmp_path)
    trusted = (ca / "Deck-Scout-Home-CA.cer").read_bytes()
    client = ssl.create_default_context(cafile=ca / "ca.pem")

    def certificate(hostname):
        server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server.load_cert_chain(tmp_path / "current/server.pem", tmp_path / "current/server.key")
        left, right = socket.socketpair()

        def serve():
            try:
                with server.wrap_socket(left, server_side=True):
                    pass
            except ssl.SSLError:
                left.close()

        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(serve)
            with right, client.wrap_socket(right, server_hostname=hostname) as probe:
                return probe.getpeercert(binary_form=True)

    first = issue_leaf(tmp_path, "deck-mac.local")
    activate_leaf(tmp_path, first)
    original = certificate("deck-mac.local")
    renewed = issue_leaf(tmp_path, "deck-mac.local")
    activate_leaf(tmp_path, renewed)
    assert certificate("deck-mac.local") != original
    assert (ca / "Deck-Scout-Home-CA.cer").read_bytes() == trusted
    assert (ca / "ca.key").stat().st_mode & 0o777 == 0o600
    assert (renewed / "server.key").stat().st_mode & 0o777 == 0o600
    with pytest.raises(ssl.SSLCertVerificationError):
        certificate("other.local")

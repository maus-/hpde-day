import ssl
import hashlib
from importlib.resources import files


def test_intermediate_chain_keeps_tls_verification():
    from ca_hpde_tracker.fetch import build_tls_context

    context = build_tls_context()
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname
    pem = files("ca_hpde_tracker").joinpath("certs/gdig2.pem").read_text()
    assert (
        hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()
        == "973a41276ffd01e027a2aad49e34c37846d3e976ff6a620b6712e33832041aa6"
    )

from datetime import datetime, timedelta, timezone

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

from nfse.certificado import CertificadoInvalido, carregar_certificado, dias_para_vencer, vencido

CN = "EMPRESA TESTE:12345678000199"
SENHA = "segredo"


def _gerar_pfx(senha: str = SENHA, dias: int = 20) -> bytes:
    chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nome = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, CN)])
    agora = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(nome)
        .issuer_name(nome)
        .public_key(chave.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(agora - timedelta(days=1))
        .not_valid_after(agora + timedelta(days=dias))
        .sign(chave, hashes.SHA256())
    )
    return pkcs12.serialize_key_and_certificates(
        b"teste", chave, cert, None, serialization.BestAvailableEncryption(senha.encode())
    )


def test_carrega_pfx_valido():
    cert = carregar_certificado(_gerar_pfx(), SENHA)
    assert cert.titular == CN
    assert cert.senha == SENHA


def test_senha_errada_levanta():
    with pytest.raises(CertificadoInvalido):
        carregar_certificado(_gerar_pfx(), "errada")


def test_bytes_invalidos_levanta():
    with pytest.raises(CertificadoInvalido):
        carregar_certificado(b"lixo", "x")


def test_dias_para_vencer():
    cert = carregar_certificado(_gerar_pfx(), SENHA)
    assert abs(dias_para_vencer(cert, datetime.now(timezone.utc)) - 20) <= 1


def test_repr_nao_expoe_senha():
    cert = carregar_certificado(_gerar_pfx(), SENHA)
    assert SENHA not in repr(cert)
    assert "pfx" not in repr(cert)


def test_vencido():
    cert = carregar_certificado(_gerar_pfx(), SENHA)
    agora = datetime.now(timezone.utc)
    assert not vencido(cert, agora)
    assert vencido(cert, agora + timedelta(days=40))

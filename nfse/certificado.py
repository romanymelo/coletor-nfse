import warnings
from dataclasses import dataclass, field
from datetime import datetime, timezone

from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

MENSAGEM_INVALIDO = "Senha incorreta ou arquivo não é um certificado .pfx válido."


class CertificadoInvalido(Exception):
    pass


@dataclass(frozen=True)
class Certificado:
    pfx: bytes = field(repr=False)
    senha: str = field(repr=False)
    titular: str
    validade: datetime  # not-valid-after, timezone-aware (UTC)


def carregar_certificado(pfx: bytes, senha: str) -> Certificado:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)  # fallback BER
            _, cert, _ = pkcs12.load_key_and_certificates(pfx, senha.encode("utf-8"))
        if cert is None:
            raise ValueError("sem certificado")
        cn = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
        titular = cn[0].value if cn else cert.subject.rfc4514_string()
        return Certificado(pfx, senha, str(titular), cert.not_valid_after_utc)
    except Exception as exc:
        raise CertificadoInvalido(MENSAGEM_INVALIDO) from exc


def dias_para_vencer(cert: Certificado, hoje: datetime) -> int:
    """Dias inteiros até o vencimento. `hoje` naive é tratado como UTC."""
    if hoje.tzinfo is None:
        hoje = hoje.replace(tzinfo=timezone.utc)
    return (cert.validade - hoje).days


def vencido(cert: Certificado, hoje: datetime) -> bool:
    return dias_para_vencer(cert, hoje) < 0

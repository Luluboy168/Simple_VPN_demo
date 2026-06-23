"""
crypto.py — AES-256-GCM 加 / 解密封裝

封裝格式:
    [ nonce: 12 bytes ] + [ ciphertext + GCM tag: N+16 bytes ]
"""
import os
import hashlib
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag

NONCE_LEN = 12  # GCM 推薦 96-bit nonce


def derive_key(passphrase: str) -> bytes:
    """
    預共享密語轉成固定256-bit金鑰
    """
    return hashlib.sha256(passphrase.encode("utf-8")).digest()


class TunnelCrypto:
    """AES-256-GCM 加解密"""

    def __init__(self, key: bytes):
        assert len(key) == 32, "AES-256 需要 32-byte 金鑰"
        self._aesgcm = AESGCM(key)

    def encrypt(self, plaintext: bytes) -> bytes:
        nonce = os.urandom(NONCE_LEN)
        ct = self._aesgcm.encrypt(nonce, plaintext, None)  # aad=None
        return nonce + ct

    def decrypt(self, blob: bytes):
        if len(blob) < NONCE_LEN + 16:   # 至少要有 nonce + 16-byte tag
            return None
        nonce, ct = blob[:NONCE_LEN], blob[NONCE_LEN:]
        try:
            return self._aesgcm.decrypt(nonce, ct, None)
        except InvalidTag:
            return None  # 完整性驗證失敗,丟棄此封包


if __name__ == "__main__":
    k = derive_key("my-shared-secret")
    tc = TunnelCrypto(k)
    msg = b"hello, this pretends to be an IP packet"
    blob = tc.encrypt(msg)
    assert tc.decrypt(blob) == msg
    bad = bytearray(blob); bad[-1] ^= 0xFF
    assert tc.decrypt(bytes(bad)) is None
    print("[crypto] AES-256-GCM self-test OK")

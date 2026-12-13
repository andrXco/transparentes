from hashlib import sha256


class Sha256EventHasher:
    def digest(self, payload: bytes) -> str:
        return sha256(payload).hexdigest()

"""Reticulum transport adapter: small stable API over vendored RNS.

Provides:
- ReticulumAdapter.start(config_path)
- ReticulumAdapter.stop()
- register_request_handler(path, handler, allow)
- request(destination_hash, path, body) -> bytes
- get_peers()
- create_link(peer_id) -> RNS.Link

This adapter is intentionally minimal so higher layers (PCOS, updater)
can depend on a stable interface even if the underlying RNS vendored code
changes.
"""
from typing import Any, Callable, Optional
import os

try:
    import RNS
    from RNS.Destination import Destination
except Exception:
    RNS = None

class ReticulumAdapter:
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = os.path.expanduser(config_path or '~/.reticulum')
        self._rns = None
        self._identity = None
        self._destination = None

    def start(self):
        if RNS is None:
            raise RuntimeError('RNS library not available')
        self._rns = RNS.Reticulum(self.config_path)

    def stop(self):
        # RNS library may provide a stop/shutdown; safe no-op for now
        self._rns = None

    def load_identity(self, identity_path: str):
        path = os.path.expanduser(identity_path)
        if not os.path.exists(path):
            raise FileNotFoundError(path)
        self._identity = RNS.Identity.from_file(path)
        return self._identity

    def create_identity(self):
        if RNS is None:
            raise RuntimeError('RNS library not available')
        self._identity = RNS.Identity()
        return self._identity

    def register_destination(self, app_name: str, aspect: str):
        if self._identity is None:
            raise RuntimeError('Identity not loaded/created')
        self._destination = Destination(self._identity, Destination.IN, Destination.SINGLE, app_name, aspect)
        self._destination.set_proof_strategy(Destination.PROVE_ALL)
        return self._destination

    def register_request_handler(self, path: str, handler: Callable, allow: Any = None):
        if self._destination is None:
            raise RuntimeError('Destination not created')
        allow = allow if allow is not None else Destination.ALLOW_ALL
        self._destination.register_request_handler(path=path, response_generator=handler, allow=allow)

    def request(self, destination_hash_hex: str, app_name: str, aspect: str, body: Optional[bytes] = None, timeout: int = 30) -> Optional[bytes]:
        if RNS is None:
            raise RuntimeError('RNS library not available')
        dst = bytes.fromhex(destination_hash_hex)
        out = Destination(dst, Destination.OUT, Destination.SINGLE, app_name, aspect)
        return out.request(body)

    def get_peers(self):
        # Return RNS path table entries if available
        if self._rns is None:
            return []
        return self._rns.get_path_table()

    def create_link(self, peer_destination_hash_hex: str):
        if self._rns is None:
            raise RuntimeError('RNS library not available')
        peer_bytes = bytes.fromhex(peer_destination_hash_hex)
        link = RNS.Link(peer_bytes)
        return link

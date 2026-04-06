"""Reticulum transport adapter: small stable API over vendored RNS.

Provides both synchronous and asyncio-friendly interfaces with timeouts
and basic error handling so higher layers (PCOS, updater) can call the
network safely from different execution styles.

API (sync):
- ReticulumAdapter.start()
- ReticulumAdapter.stop()
- ReticulumAdapter.load_identity(path)
- ReticulumAdapter.create_identity()
- ReticulumAdapter.register_destination(app_name, aspect)
- ReticulumAdapter.register_request_handler(path, handler, allow)
- ReticulumAdapter.request(destination_hash_hex, app_name, aspect, body=None, timeout=30)
- ReticulumAdapter.get_peers()
- ReticulumAdapter.create_link(peer_destination_hash_hex)

API (async):
- AsyncReticulumAdapter wraps ReticulumAdapter and exposes async_request(..., timeout=30)

Notes:
- request() runs the blocking RNS call in a thread with a timeout.
- async_request() uses asyncio to run the blocking call in the loop's executor
  and enforces timeout with asyncio.wait_for.
- This adapter is intentionally small; expand as needed.
"""
from typing import Any, Callable, Optional, List, Dict
import os
import logging
import concurrent.futures
import asyncio

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# Exceptions
class AdapterError(Exception):
    pass

class ReticulumUnavailableError(AdapterError):
    pass

class RequestTimeoutError(AdapterError):
    pass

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
        # executor used for running blocking RNS calls
        self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=4)

    def start(self):
        if RNS is None:
            logger.error('RNS library not available')
            raise ReticulumUnavailableError('RNS library not available')
        logger.info('Starting Reticulum with config %s', self.config_path)
        self._rns = RNS.Reticulum(self.config_path)

    def stop(self):
        # Attempt graceful shutdown if provided; otherwise clear refs
        try:
            if hasattr(self._rns, 'stop'):
                self._rns.stop()
        except Exception:
            logger.exception('Error stopping RNS')
        self._rns = None
        # don't shutdown executor — keep for reuse

    def load_identity(self, identity_path: str):
        path = os.path.expanduser(identity_path)
        if not os.path.exists(path):
            raise FileNotFoundError(path)
        self._identity = RNS.Identity.from_file(path)
        return self._identity

    def create_identity(self):
        if RNS is None:
            raise ReticulumUnavailableError('RNS library not available')
        self._identity = RNS.Identity()
        return self._identity

    def register_destination(self, app_name: str, aspect: str):
        if self._identity is None:
            raise AdapterError('Identity not loaded/created')
        self._destination = Destination(self._identity, Destination.IN, Destination.SINGLE, app_name, aspect)
        self._destination.set_proof_strategy(Destination.PROVE_ALL)
        return self._destination

    def register_request_handler(self, path: str, handler: Callable, allow: Any = None):
        if self._destination is None:
            raise AdapterError('Destination not created')
        allow = allow if allow is not None else Destination.ALLOW_ALL
        self._destination.register_request_handler(path=path, response_generator=handler, allow=allow)

    def _blocking_request(self, destination_hash_hex: str, app_name: str, aspect: str, body: Optional[bytes]) -> Optional[bytes]:
        if RNS is None:
            raise ReticulumUnavailableError('RNS library not available')
        try:
            dst = bytes.fromhex(destination_hash_hex)
        except Exception as e:
            raise AdapterError('Invalid destination hash') from e
        try:
            out = Destination(dst, Destination.OUT, Destination.SINGLE, app_name, aspect)
            resp = out.request(body)
            return resp
        except Exception as e:
            logger.exception('Error during blocking request')
            raise AdapterError('Request failed') from e

    def request(self, destination_hash_hex: str, app_name: str, aspect: str, body: Optional[bytes] = None, timeout: int = 30) -> Optional[bytes]:
        """Synchronous request with timeout. Runs RNS call in a thread pool."""
        future = self._executor.submit(self._blocking_request, destination_hash_hex, app_name, aspect, body)
        try:
            return future.result(timeout=timeout)
        except concurrent.futures.TimeoutError:
            future.cancel()
            logger.warning('Request to %s timed out after %s seconds', destination_hash_hex, timeout)
            raise RequestTimeoutError(f'Request timed out after {timeout}s')
        except Exception as e:
            logger.exception('Request failed')
            raise AdapterError('Request failed') from e

    def get_peers(self) -> List[Dict[str, Any]]:
        # Return simplified peer list from RNS path table if available
        if self._rns is None:
            return []
        try:
            table = self._rns.get_path_table() if hasattr(self._rns, 'get_path_table') else None
            if not table:
                return []
            # normalize entries if possible
            peers = []
            for entry in table:
                try:
                    peers.append({
                        'destination': getattr(entry, 'destination', None),
                        'last_seen': getattr(entry, 'last_seen', None),
                        'rtt': getattr(entry, 'rtt', None)
                    })
                except Exception:
                    continue
            return peers
        except Exception:
            logger.exception('Failed to retrieve peers')
            return []

    def create_link(self, peer_destination_hash_hex: str):
        if self._rns is None:
            raise ReticulumUnavailableError('RNS library not available')
        try:
            peer_bytes = bytes.fromhex(peer_destination_hash_hex)
            link = RNS.Link(peer_bytes)
            return link
        except Exception as e:
            logger.exception('Failed to create link')
            raise AdapterError('create_link failed') from e


class AsyncReticulumAdapter:
    """Async wrapper around ReticulumAdapter to call request() without blocking
    the asyncio event loop.

    Usage:
      adapter = ReticulumAdapter(...)
      adapter.start()
      async_adapter = AsyncReticulumAdapter(adapter)
      data = await async_adapter.async_request(dest_hash, 'update', 'manifest', b'', timeout=10)
    """
    def __init__(self, adapter: ReticulumAdapter):
        self.adapter = adapter

    async def async_request(self, destination_hash_hex: str, app_name: str, aspect: str, body: Optional[bytes] = None, timeout: int = 30) -> Optional[bytes]:
        loop = asyncio.get_running_loop()
        # run blocking request in executor and enforce timeout with asyncio.wait_for
        try:
            coro = loop.run_in_executor(None, self.adapter._blocking_request, destination_hash_hex, app_name, aspect, body)
            resp = await asyncio.wait_for(coro, timeout=timeout)
            return resp
        except asyncio.TimeoutError:
            logger.warning('Async request to %s timed out after %s seconds', destination_hash_hex, timeout)
            raise RequestTimeoutError(f'Async request timed out after {timeout}s')
        except Exception as e:
            logger.exception('Async request failed')
            raise AdapterError('Async request failed') from e

    async def async_get_peers(self) -> List[Dict[str, Any]]:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self.adapter.get_peers)

    # convenience methods to mimic adapter API
    async def async_start(self):
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self.adapter.start)

    async def async_stop(self):
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self.adapter.stop)

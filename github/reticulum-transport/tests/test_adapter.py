import time
import pytest
import concurrent.futures

from src.reticulum_adapter import ReticulumAdapter, AsyncReticulumAdapter, RequestTimeoutError

class DummyAdapter(ReticulumAdapter):
    def __init__(self):
        super().__init__()
        self._called = False

    def _blocking_request(self, destination_hash_hex, app_name, aspect, body):
        # simulate a long-running blocking call
        time.sleep(2)
        return b'response'

def test_sync_request_timeout():
    adapter = DummyAdapter()
    # call request with short timeout
    with pytest.raises(RequestTimeoutError):
        adapter.request('00'*32, 'app', 'aspect', b'', timeout=0.5)

@pytest.mark.asyncio
async def test_async_request_timeout():
    adapter = DummyAdapter()
    async_adapter = AsyncReticulumAdapter(adapter)
    with pytest.raises(RequestTimeoutError):
        await async_adapter.async_request('00'*32, 'app', 'aspect', b'', timeout=0.5)

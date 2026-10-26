import asyncio

from alchify_clinics.config import _boolean
from alchify_clinics.telephony.live_prewarmer import LiveCallManager


class FakeController:
    def __init__(self):
        self.prewarm_ready_event = asyncio.Event()
        self.activo = True
        self.closed = False

    async def ejecutar(self):
        self.prewarm_ready_event.set()
        await asyncio.Event().wait()

    def detener(self):
        self.activo = False
        self.closed = True


def test_saludo_grabacion_booleano_y_ausente(monkeypatch):
    monkeypatch.delenv("SALUDO_GRABACION", raising=False)
    assert _boolean("SALUDO_GRABACION", False) is False
    monkeypatch.setenv("SALUDO_GRABACION", "false")
    assert _boolean("SALUDO_GRABACION", True) is False
    monkeypatch.setenv("SALUDO_GRABACION", "true")
    assert _boolean("SALUDO_GRABACION", False) is True


def test_prewarm_separa_llamadas_por_call_sid_y_limpia_ttl():
    async def run():
        manager = LiveCallManager(ttl_seconds=0.1)
        first = await manager.prepare("CA-1", FakeController)
        second = await manager.prepare("CA-2", FakeController)
        await manager.wait_briefly(first, 0.1)
        assert await manager.take("CA-1") is first
        await asyncio.sleep(0.12)
        assert second.controller.closed is True
        await manager.close()

    asyncio.run(run())


def test_media_antes_de_listo_no_descarta_la_sesion():
    async def run():
        manager = LiveCallManager(ttl_seconds=1)
        pending = await manager.prepare("CA-race", FakeController)
        assert await manager.take("CA-race") is pending
        assert pending.controller.activo is True
        pending.controller.detener()
        pending.task.cancel()
        await asyncio.gather(pending.task, return_exceptions=True)

    asyncio.run(run())

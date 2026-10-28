"""Un presupuesto de espera de proveedor, independiente del detector de voz."""

import asyncio
import time


RESPONSE_WAIT_SECONDS = 8.0


class LiveResponseTimeout(TimeoutError):
    """La sesión no produjo audio reproducible dentro de su presupuesto."""


class LiveToolLoopError(LiveResponseTimeout):
    """La generación repite una herramienta fallida sin un nuevo turno cliente."""


class ResponseWaitBudget:
    def __init__(self, seconds=RESPONSE_WAIT_SECONDS, clock=time.monotonic):
        self.seconds = seconds
        self.clock = clock
        self.active = False
        self._remaining = seconds
        self._started = None
        self._changed = asyncio.Event()

    @property
    def remaining(self):
        return self._remaining - (self.clock() - self._started if self._started is not None else 0)

    def start(self):
        self.active = True
        self._remaining = self.seconds
        self._started = self.clock()
        self._changed.set()

    def pause(self):
        if self.active and self._started is not None:
            self._remaining = self.remaining
            self._started = None
            self._changed.set()

    def resume(self):
        if self.active and self._started is None:
            self._started = self.clock()
            self._changed.set()

    def cancel(self):
        self.active = False
        self._started = None
        self._changed.set()

    async def wait_expired(self):
        """Vigila el presupuesto de la sesión; el supervisor cancela esta tarea."""
        while True:
            self._changed.clear()
            if not self.active or self._started is None:
                await self._changed.wait()
                continue
            remaining = self.remaining
            if remaining <= 0:
                raise LiveResponseTimeout("Gemini no entregó audio reproducible a tiempo")
            try:
                await asyncio.wait_for(self._changed.wait(), remaining)
            except asyncio.TimeoutError:
                # Volver a comprobar estado/reloj para resolver carreras con pausa/cancelación.
                if self.active and self._started is not None and self.remaining <= 0:
                    raise LiveResponseTimeout("Gemini no entregó audio reproducible a tiempo") from None

"""Ciclo de vida de sesiones Live iniciadas antes del Media Stream de Twilio."""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Callable


@dataclass
class PendingLiveCall:
    call_sid: str
    controller: object
    created_at: float = field(default_factory=time.monotonic)
    task: asyncio.Task | None = None
    ttl_task: asyncio.Task | None = None
    error: BaseException | None = None


class LiveCallManager:
    """Prewarms independientes, indexados por CallSid y con TTL defensivo."""

    def __init__(self, *, ttl_seconds: float, logger: Callable[[str], None] = print):
        self._ttl_seconds, self._logger = ttl_seconds, logger
        self._calls: dict[str, PendingLiveCall] = {}
        self._lock = asyncio.Lock()

    async def prepare(
        self, call_sid: str, factory: Callable[[], object]
    ) -> PendingLiveCall:
        async with self._lock:
            old = self._calls.pop(call_sid, None)
            if old:
                await self._close(old, "CallSid duplicado")
            pending = PendingLiveCall(call_sid, factory())
            self._calls[call_sid] = pending
            pending.task = asyncio.create_task(pending.controller.ejecutar())
            pending.task.add_done_callback(
                lambda task: self._record_completion(pending, task)
            )
            pending.ttl_task = asyncio.create_task(self._expire(call_sid, pending))
            return pending

    def _record_completion(self, pending, task):
        if not task.cancelled():
            try:
                pending.error = task.exception()
            except asyncio.CancelledError:
                pass

    async def wait_briefly(self, pending, timeout: float) -> None:
        try:
            await asyncio.wait_for(
                asyncio.shield(pending.controller.prewarm_ready_event.wait()), timeout
            )
        except asyncio.TimeoutError:
            self._logger(
                f"[LIVE] Prewarm de {pending.call_sid} sigue en curso tras {timeout:.2f}s."
            )

    async def take(self, call_sid: str | None):
        if not call_sid:
            return None
        async with self._lock:
            pending = self._calls.pop(call_sid, None)
        if pending and pending.ttl_task:
            pending.ttl_task.cancel()
        return pending

    async def discard(self, call_sid: str | None, reason: str) -> None:
        if not call_sid:
            return
        async with self._lock:
            pending = self._calls.pop(call_sid, None)
        if pending:
            await self._close(pending, reason)

    async def _expire(self, call_sid, expected):
        try:
            await asyncio.sleep(self._ttl_seconds)
            async with self._lock:
                if self._calls.get(call_sid) is not expected:
                    return
                self._calls.pop(call_sid, None)
            await self._close(expected, "TTL sin conexión /media")
        except asyncio.CancelledError:
            raise

    async def _close(self, pending, reason):
        self._logger(f"[LIVE] Liberando prewarm {pending.call_sid}: {reason}.")
        pending.controller.detener()
        tasks = [
            t
            for t in (pending.task, pending.ttl_task)
            if t and t is not asyncio.current_task()
        ]
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def close(self):
        async with self._lock:
            calls, self._calls = list(self._calls.values()), {}
        await asyncio.gather(
            *(self._close(call, "apagado del servicio") for call in calls),
            return_exceptions=True,
        )

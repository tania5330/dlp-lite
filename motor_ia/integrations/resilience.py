"""Utilidades de resiliencia compartidas por todos los clientes.

Incluye:
- ``CircuitBreaker``: corta las llamadas a un servicio cuando acumula
  ``fail_threshold`` fallos consecutivos, reabriéndose tras ``reset_after`` segundos.
  Requisito explícito del proyecto (3 fallos → apertura 60 s para LangFlow).
- ``run_sync``: ejecuta una corrutina desde código síncrono (Streamlit) sin romper
  cuando ya hay un event loop en marcha (FastAPI).
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import threading
import time


class CircuitBreakerOpen(RuntimeError):
    """Se lanza cuando el circuito está abierto y debe usarse el *fallback*."""


class CircuitBreaker:
    """Circuit breaker thread-safe de contador simple."""

    def __init__(self, fail_threshold: int = 3, reset_after: float = 60.0, name: str = "breaker") -> None:
        self.fail_threshold = fail_threshold
        self.reset_after = reset_after
        self.name = name
        self._fails = 0
        self._opened_at = 0.0
        self._lock = threading.Lock()

    def allow(self) -> bool:
        """True si se puede intentar la llamada; False si el circuito está abierto."""
        with self._lock:
            if self._fails < self.fail_threshold:
                return True
            if time.monotonic() - self._opened_at > self.reset_after:
                self._fails = 0  # half-open: se permite un intento de sondeo
                return True
            return False

    def on_success(self) -> None:
        with self._lock:
            self._fails = 0

    def on_failure(self) -> None:
        with self._lock:
            self._fails += 1
            if self._fails >= self.fail_threshold:
                self._opened_at = time.monotonic()

    @property
    def is_open(self) -> bool:
        with self._lock:
            return self._fails >= self.fail_threshold and (time.monotonic() - self._opened_at) <= self.reset_after

    @property
    def failures(self) -> int:
        with self._lock:
            return self._fails


def run_sync(coro):
    """Ejecuta ``coro`` desde contexto síncrono.

    - Si no hay event loop en el hilo actual (caso de Streamlit): ``asyncio.run``.
    - Si ya hay uno (caso de un endpoint async de FastAPI): se ejecuta en un hilo nuevo
      para no anidar loops.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(asyncio.run, coro).result()

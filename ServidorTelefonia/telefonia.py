import os
import sys
import threading
import traceback
import time

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NUCLEO_PATH = os.path.join(PROJECT_ROOT, "NucleoAlchi")
if NUCLEO_PATH not in sys.path:
    sys.path.insert(0, NUCLEO_PATH)

from config import Config
from llm_provider import obtener_cliente
from reservas import GestorReservas
from voice.sentence_splitter import dividir_en_frases
from voice.stt import transcribir_streaming_telefonia
from voice.tts import sintetizar_telefonia, sintetizar_streaming_telefonia

try:
    from .telefonia_audio import trocear_frames
    from .telefonia_logger import get_call_logger
except Exception:
    from telefonia_audio import trocear_frames
    from telefonia_logger import get_call_logger


class LlamadaTelefonica(threading.Thread):
    """Gestiona una llamada: escucha (STT) → piensa (LLM) → habla (TTS).

    Reutiliza el flujo de `procesar_turno`. El audio entrante llega por
    `inbound` (mu-law) y la voz sintetizada se deja en `outbound` (frames
    mu-law de 20 ms) para que el bucle async la envíe a Twilio.
    """

    def __init__(self, telefono, inbound, outbound, carta_md, horario_md, call_suffix=None, saludo_cache=None):
        super().__init__(name="LlamadaTelefonica", daemon=True)
        self.telefono = telefono
        self.inbound = inbound
        self.outbound = outbound
        self.activo = True
        self.call_suffix = call_suffix
        self.saludo_cache = saludo_cache
        self.logger = get_call_logger(telefono)

        self.carta_md = carta_md
        self.horario_md = horario_md
        self.cliente = obtener_cliente()

        from main import procesar_turno  # import perezoso para evitar ciclos
        self._procesar_turno = procesar_turno
        self.gestor = GestorReservas(llm_client=self.cliente)
        self.historial = []

    def _hablar(self, texto):
        """Sintetiza una frase a mu-law y la encola en frames para Twilio."""
        if not texto or not texto.strip():
            return
        try:
            mulaw = sintetizar_telefonia(texto)
        except Exception as e:
            self.logger.error(f"[TELEFONIA] Error TTS: {e}")
            return
        for frame in trocear_frames(mulaw):
            if not self.activo:
                return
            self.outbound.put(frame)

    def _hablar_desde_cache(self, mulaw_cache):
        """Encola frames pre-generados respetando el pacing real de 20 ms/frame.

        Esto asegura que el hilo de llamada bloquea el tiempo real de reproducción
        del saludo, de modo que el STT no empieza hasta que el usuario ha tenido
        tiempo de escuchar el saludo completo y comenzar a hablar.
        """
        for frame in trocear_frames(mulaw_cache):
            if not self.activo:
                return
            self.outbound.put(frame)
            time.sleep(0.02)  # 20 ms/frame = ritmo real de Twilio

    def run(self):
        try:
            self.logger.info(f"[TELEFONIA] Llamada iniciada ({self.telefono}).")

            t0_saludo = time.perf_counter()
            if self.saludo_cache:
                self._hablar_desde_cache(self.saludo_cache)
            else:
                self._hablar(Config.VOZ_SALUDO_INICIAL)
            t1_saludo = time.perf_counter()
            self.logger.info(f"[LATENCIA] L0 (Saludo reproducido): {t1_saludo - t0_saludo:.2f}s")

            while self.activo:
                self.inbound.clear()

                t0_stt = time.perf_counter()
                texto_usuario = ""
                try:
                    for texto, is_final in transcribir_streaming_telefonia(self.inbound):
                        if not self.activo:
                            return
                        if texto.strip():
                            texto_usuario = texto.strip()
                        if is_final and texto_usuario:
                            break
                except Exception as e:
                    self.logger.error(f"[TELEFONIA] Error STT: {e}")
                    break
                t1_stt = time.perf_counter()

                if not self.activo:
                    return
                if not texto_usuario:
                    continue

                self.logger.info(f"[TELEFONIA] Usuario: {texto_usuario!r} (Latencia STT/VAD: {t1_stt - t0_stt:.2f}s)")

                stream = self._procesar_turno(
                    texto_usuario,
                    self.cliente,
                    self.carta_md,
                    self.horario_md,
                    self.gestor,
                    self.historial,
                    logger=self.logger
                )

                _primer_audio_logueado = [False]
                ts = {"t1_llm": None}

                def on_primer_frame():
                    if not _primer_audio_logueado[0]:
                        _primer_audio_logueado[0] = True
                        t_audio = time.perf_counter()
                        self.logger.info(f"[LATENCIA] L6 (Sistema Total + STT): {t_audio - t1_stt:.2f}s")
                        if ts["t1_llm"]:
                            self.logger.info(f"[LATENCIA] L5 (TTS hasta 1er audio): {t_audio - ts['t1_llm']:.2f}s")

                def iter_frases():
                    first_token = True
                    for frase in dividir_en_frases(stream):
                        if first_token:
                            t1_llm = time.perf_counter()
                            ts["t1_llm"] = t1_llm
                            self.logger.info(f"[LATENCIA] L4 (LLM Frase completada, inc. backend): {t1_llm - t1_stt:.2f}s")
                            first_token = False
                        if not self.activo:
                            break
                        self.logger.info(f"[TELEFONIA] Alchi (streaming): {frase!r}")
                        yield frase

                sintetizar_streaming_telefonia(iter_frases(), self.outbound, lambda: self.activo, logger=self.logger, on_primer_frame=on_primer_frame)

                if self.gestor.ultima_accion in ["RESERVA_CONFIRMADA", "CANCELACION_CONFIRMADA", "MODIFICACION_CONFIRMADA", "RESERVA_PENDIENTE_WHATSAPP"]:
                    self.logger.info(f"[TELEFONIA] Flujo finalizado con éxito. Colgando llamada.")
                    self.colgar()
                    break

        except Exception:
            self.logger.error(f"[TELEFONIA] Error en el hilo de llamada:\n" + traceback.format_exc())
        finally:
            self.activo = False
            self.logger.info(f"[TELEFONIA] Hilo de llamada finalizado.")

    def colgar(self):
        self.activo = False
        self.inbound.close()

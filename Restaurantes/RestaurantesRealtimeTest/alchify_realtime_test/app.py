from __future__ import annotations

import asyncio
import getpass
import json
import re
import sys
from pathlib import Path

from .api_client import RestaurantApiClient
from .database import TestDatabase
from .models import Issue, RestaurantProfile, SessionResult, TranscriptTurn
from .oracles import deterministic_issues
from .profiles import ProfileStore
from .reporting import RunReporter
from .settings import BACKEND_DIR, PROJECT_DIR, Settings


def _create_profile() -> RestaurantProfile:
    print("\nNuevo perfil (las credenciales no se guardarán)")
    name = input("Nombre visible del restaurante: ").strip()
    restaurant_id = input("Identificador, por ejemplo caprichos-salinas: ").strip().lower()
    api_url = input("URL base de la API: ").strip()
    default_assets = f"../RestaurantesBackend/alchify-{restaurant_id}-assets"
    assets_dir = input(f"Carpeta local de assets [{default_assets}]: ").strip() or default_assets
    return RestaurantProfile(name=name, restaurant_id=restaurant_id, api_url=api_url, assets_dir=assets_dir)


def _select_profile(store: ProfileStore) -> RestaurantProfile:
    profiles = store.load()
    while True:
        print("\nRestaurante que se va a probar")
        for index, profile in enumerate(profiles, start=1):
            print(f"  {index}. {profile.name} ({profile.restaurant_id})")
        print(f"  {len(profiles) + 1}. Crear un perfil")
        raw = input("Selecciona una opción: ").strip()
        try:
            choice = int(raw)
        except ValueError:
            print("Introduce un número válido.")
            continue
        if 1 <= choice <= len(profiles):
            return profiles[choice - 1]
        if choice == len(profiles) + 1:
            profile = _create_profile()
            profiles.append(profile)
            store.save(profiles)
            return profile
        print("Opción no válida.")


def _session_limit() -> int:
    raw = input("Número de sesiones [0 = hasta Ctrl+C]: ").strip() or "0"
    try:
        value = int(raw)
    except ValueError as error:
        raise RuntimeError("El número de sesiones debe ser un entero.") from error
    if value < 0:
        raise RuntimeError("El número de sesiones no puede ser negativo.")
    return value


def _select_channel() -> str:
    while True:
        print("\nCanal que se va a probar")
        print("  1. Voz (Gemini Live)")
        print("  2. WhatsApp (chatbot local)")
        choice = input("Selecciona una opción: ").strip()
        if choice == "1":
            return "voice"
        if choice == "2":
            return "whatsapp"
        print("Opción no válida.")


def _restaurant_context(profile: RestaurantProfile, snapshot, channel: str) -> dict:
    return {
        "name": profile.name,
        "timezone": snapshot.timezone,
        "locations": [location.model_dump() for location in snapshot.locations],
        "schedule": [period.model_dump() for period in snapshot.periods],
        "maximum_table_capacity": max(table.capacidad for table in snapshot.tables),
        "channel": channel,
    }


def _has_prepared_proposal(tool_events) -> bool:
    for event in tool_events:
        response = event.response if isinstance(event.response, dict) else {}
        if response.get("estado") == "propuesta_preparada":
            return True
    return False


def _asks_for_confirmation(text: str) -> bool:
    return bool(re.search(
        r"(?:¿|\b)(?:es|está|esta|todo)\s+correct[oa]|(?:¿|\b)confirmas?\b",
        text or "", re.IGNORECASE,
    ))


async def _run_session(number, settings, profile, snapshot, database, agent, reporter, channel: str) -> None:
    if channel == "voice":
        from .live_runner import LiveConversation

        conversation_factory = lambda: LiveConversation(logger=lambda message: None)
    else:
        from .whatsapp_runner import WhatsAppConversation

        conversation_factory = lambda: WhatsAppConversation(session_number=number)

    usage_before = agent.usage_snapshot()
    intent = await agent.invent_intent(_restaurant_context(profile, snapshot, channel))
    result = SessionResult(number=number, intent=intent.model_dump(), channel=channel)
    seeded = None
    confirmation_retries = 0
    print(f"\n{'=' * 72}\nSESIÓN {number}: {intent.title}\nObjetivo: {intent.goal}\n{'=' * 72}")
    try:
        seeded = database.reset(seed_existing_reservation=intent.requires_existing_reservation)
        result.database_before = database.reservation_snapshot()
        async with asyncio.timeout(settings.session_timeout_seconds):
            async with conversation_factory() as conversation:
                next_message = intent.opening_message
                for turn_number in range(1, settings.max_turns + 1):
                    if not next_message.strip():
                        break
                    print(f"\nCliente: {next_message}")
                    result.transcript.append(TranscriptTurn(role="user", text=next_message))
                    answer, events = await conversation.send_turn(next_message)
                    if channel == "voice":
                        result.tools.extend(events)
                        for event in events:
                            print(f"  [tool] {event.name}({json.dumps(event.arguments, ensure_ascii=False)})")
                    else:
                        result.whatsapp_events.extend(events)
                        for event in events:
                            print(
                                f"  [whatsapp] sid={event.message_sid} intent={event.intent} "
                                f"duplicate={event.duplicate} target={event.reservation_id} source={event.selection_source}"
                            )
                    answer_was_empty = not answer
                    answer = answer or "[Sin transcripción de salida]"
                    print(f"Alchi: {answer}")
                    result.transcript.append(TranscriptTurn(role="assistant", text=answer))
                    # Gemini Live nativo puede requerir un turno adicional
                    # para vocalizar el resumen posterior a una tool response
                    # cuando lo estimulamos con texto. Este mensaje no cambia
                    # ningún dato de reserva; fuerza una única recuperación y
                    # el silencio queda documentado en la traza.
                    if channel == "voice" and answer_was_empty and _has_prepared_proposal(events):
                        next_message = "¿Me puede confirmar los datos de la reserva, por favor?"
                        continue
                    # En la modalidad textual de Live, un "sí" puede llegar
                    # un turno antes de que el modelo lo convierta en la tool
                    # confirmar_*. Repetimos como máximo dos veces la misma
                    # aceptación tras un resumen explícito; nunca inventamos
                    # datos ni confirmamos desde el simulador.
                    if _asks_for_confirmation(answer) and confirmation_retries < 2:
                        confirmation_retries += 1
                        next_message = "Sí, correcto."
                        continue
                    if channel == "voice" and answer_was_empty and confirmation_retries and not events and confirmation_retries < 2:
                        confirmation_retries += 1
                        next_message = "Sí, correcto."
                        continue
                    if channel == "voice" and any(event.name.startswith("confirmar_") for event in events):
                        confirmation_retries = 0
                    decision = await agent.next_turn(
                        intent,
                        result.transcript,
                        seeded,
                        [event.__dict__ for event in events],
                    )
                    if decision.end_session:
                        result.status = "completed"
                        break
                    next_message = decision.message
                else:
                    result.status = "turn_limit"
                    result.issues.append(Issue(
                        "medium", "turn_limit", "La conversación alcanzó el límite de turnos.",
                        f"Límite: {settings.max_turns}",
                    ))
    except TimeoutError:
        result.status = "timeout"
        result.error = f"La sesión superó {settings.session_timeout_seconds} segundos."
    except asyncio.CancelledError:
        result.status = "interrupted"
        result.error = "Ejecución interrumpida por el usuario."
        result.database_after = database.reservation_snapshot()
        result.issues.extend(deterministic_issues(result))
        reporter.write_session(result)
        raise
    except Exception as error:
        result.status = "error"
        result.error = f"{type(error).__name__}: {error}"

    result.database_after = database.reservation_snapshot()
    result.issues.extend(deterministic_issues(result))
    try:
        review = await agent.review(intent, result.transcript, [event.__dict__ for event in result.tools])
        result.issues.extend(
            Issue(item.severity, item.category, item.description, item.evidence, source="ai_observation")
            for item in review.issues
        )
    except Exception as error:
        result.issues.append(Issue(
            "low", "review_unavailable", "No se pudo ejecutar la revisión cualitativa.",
            f"{type(error).__name__}: {error}", source="ai_observation",
        ))
    usage_after = agent.usage_snapshot()
    result.usage = {key: usage_after.get(key, 0) - usage_before.get(key, 0) for key in usage_after}
    reporter.write_session(result)
    deterministic_count = sum(issue.source == "deterministic" for issue in result.issues)
    observations = sum(issue.source == "ai_observation" for issue in result.issues)
    print(f"\nResultado: {result.status} | fallos={deterministic_count} | observaciones IA={observations}")


async def _run_loop(settings, profile, snapshot, limit: int, channel: str) -> Path:
    from alchify.restaurant import initialize_restaurant_config

    from .vertex_agent import VertexTestAgent

    database = TestDatabase(profile, snapshot)
    database.reset()
    initialize_restaurant_config()
    reporter = RunReporter()
    agent = VertexTestAgent(settings)
    print(f"\nInformes: {reporter.run_dir}")
    print("La ejecución usa cuota de Vertex AI. Pulsa Ctrl+C para detenerla.\n")
    number = 1
    try:
        while limit == 0 or number <= limit:
            await _run_session(number, settings, profile, snapshot, database, agent, reporter, channel)
            reporter.write_summary(agent.usage_snapshot())
            number += 1
    finally:
        reporter.write_summary(agent.usage_snapshot())
        try:
            from alchify.database.engine import dispose_engine
            dispose_engine()
        except Exception:
            pass
    return reporter.run_dir


def main() -> None:
    print("\nAlchify Realtime Test\n")
    settings = Settings.load()
    try:
        settings.validate()
        profile = _select_profile(ProfileStore())
        username = input("Usuario de la aplicación: ").strip()
        password = getpass.getpass("Contraseña (no se guardará): ")
        print("Sincronizando horario e inventario en modo de solo lectura...")
        snapshot = RestaurantApiClient(profile).fetch_snapshot(username, password)
        print(f"Sincronizado: {len(snapshot.locations)} zonas, {len(snapshot.tables)} mesas.")
        channel = _select_channel()
        limit = _session_limit()

        settings.configure_backend_environment(profile, channel=channel)
        if str(BACKEND_DIR) not in sys.path:
            sys.path.insert(0, str(BACKEND_DIR))
        print("Aplicando migraciones en PostgreSQL de test...")
        TestDatabase.migrate()
        run_dir = asyncio.run(_run_loop(settings, profile, snapshot, limit, channel))
        print(f"\nPruebas finalizadas. Informe: {run_dir}")
    except KeyboardInterrupt:
        print("\nDetenido por el usuario. El informe parcial ha quedado guardado.")
    except Exception as error:
        print(f"\nERROR: {type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(1) from error

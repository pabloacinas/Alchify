from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker

from alchify.config import Config
from alchify.database.models import Restaurant, RestaurantResource
from alchify.reservations.domain import ReservationDomainError
from alchify.restaurant import daily_menu, documents

_documents_context = documents.current_documents_context


@pytest.fixture
def menu_store(tmp_path, monkeypatch):
    # SQL real y rollback real; PostgreSQL verifica el bloqueo en el test separado.
    engine = create_engine("sqlite://")
    Restaurant.__table__.create(engine)
    RestaurantResource.__table__.create(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    @event.listens_for(sessions, "before_flush")
    def sqlite_ids(session, *args):
        next_id = (session.execute(select(func.max(RestaurantResource.id))).scalar() or 0) + 1
        for row in session.new:
            if isinstance(row, RestaurantResource) and row.id is None:
                row.id = next_id
                next_id += 1

    @contextmanager
    def transaction():
        with sessions() as session:
            session.info["restaurant_id"] = Config.RESTAURANT_ID
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise

    monkeypatch.setattr(daily_menu, "get_db_session", transaction)
    monkeypatch.setattr(documents, "get_db_session", transaction)
    monkeypatch.setattr(Config, "RESTAURANT_ASSETS_DIR", str(tmp_path / "assets"))
    monkeypatch.setattr(Config, "RESTAURANT_ID", "menu-test")
    monkeypatch.setattr(documents, "_cache_key", None)
    monkeypatch.setattr(documents, "_cache_text", "")
    monkeypatch.setattr(documents, "current_documents_context", _documents_context)
    with transaction() as session:
        session.add(Restaurant(
            id=Config.RESTAURANT_ID, name="Test", assistant_name="Test", contact_email="test@example.com",
            reservation_duration_minutes=60, max_party_size=40, initial_greeting="Hola",
            reservation_farewell="Adiós", phone_reservation_farewell="Adiós",
            sms_reservation_template="Test", sms_cancellation_message="Test", whatsapp_reservation_template="Test",
        ))
    yield transaction, tmp_path / "assets"
    engine.dispose()


def test_new_menu_is_markdown_and_updates_conversation_context(menu_store):
    transaction, assets = menu_store
    assert daily_menu.get_daily_menu() is None
    result = daily_menu.save_daily_menu("## Primeros\n- Fabada\n\nPrecio: 18 €", None)
    assert result["object_path"] == daily_menu.MENU_PATH
    assert result["content_type"] == "text/markdown"
    assert daily_menu.get_daily_menu() == result
    assert assets.joinpath(daily_menu.MENU_PATH).read_text("utf-8") == result["content"]
    assert "Fabada" in documents.current_documents_context()
    next_menu = daily_menu.save_daily_menu("## Primeros\n- Ensalada", result["version"])
    assert "Fabada" not in documents.current_documents_context()
    assert daily_menu.get_daily_menu() == next_menu


def test_existing_uploaded_markdown_is_shared_with_document_explorer(menu_store):
    transaction, assets = menu_store
    raw = '# Menú del día\n- Ensalada\nPrecio: 13 €'.encode('utf-8')
    # Documento registrado previamente por el restaurante, fuera del editor del menú.
    documents._write(daily_menu.MENU_PATH, raw, expected=None, content_type='text/markdown')
    with transaction() as session:
        row = RestaurantResource(
            restaurant_id=Config.RESTAURANT_ID, resource_type='context_document',
            object_path=daily_menu.MENU_PATH, content_type='text/markdown',
            enabled=True, required=False, sort_order=100, sha256=documents._digest(raw),
        )
        session.add(row)
        session.flush()
        document_id = row.id
    original = documents.get_document(document_id)
    assert daily_menu.get_daily_menu() == original
    for content in ('# Menú corregido', '# Segundo cambio'):
        saved = daily_menu.save_daily_menu(content, original['version'])
        assert saved['id'] == document_id
        assert saved['object_path'] == daily_menu.MENU_PATH
        assert documents.get_document(document_id) == saved
        assert assets.joinpath(daily_menu.MENU_PATH).read_text('utf-8') == content
        assert len(documents.list_documents()) == 1
        original = saved
    edited_from_explorer = documents.update_document(document_id, '# Desde explorador', saved['version'])
    assert daily_menu.get_daily_menu() == edited_from_explorer


def test_legacy_is_only_archived_after_saving(menu_store):
    transaction, assets = menu_store
    legacy = documents.create_document("menu_del_dia.txt", "Menú antiguo\nFabada")
    assert daily_menu.get_daily_menu() == legacy
    assert not assets.joinpath(daily_menu.MENU_PATH).exists()
    saved = daily_menu.save_daily_menu("## Menú nuevo\n- Ensalada", legacy["version"])
    assert daily_menu.get_daily_menu() == saved
    assert assets.joinpath(daily_menu.LEGACY_PATH).read_text("utf-8") == legacy["content"]
    with transaction() as session:
        old = session.get(RestaurantResource, legacy["id"])
        assert old.enabled is False
    assert documents.current_documents_context() == saved["content"]


def test_markdown_wins_when_both_formats_are_active(menu_store):
    transaction, assets = menu_store
    legacy = documents.create_document("menu_del_dia.txt", "Old")
    markdown = daily_menu.save_daily_menu("# New", legacy["version"])
    with transaction() as session:
        session.get(RestaurantResource, legacy["id"]).enabled = True
    assert daily_menu.get_daily_menu()["id"] == markdown["id"]
    daily_menu.save_daily_menu("# Next", markdown["version"])
    with transaction() as session:
        assert session.get(RestaurantResource, legacy["id"]).enabled is False


def test_versions_prevent_lost_updates_and_null_cannot_overwrite(menu_store):
    saved = daily_menu.save_daily_menu("First", None)
    updated = daily_menu.save_daily_menu("Second", saved["version"])
    for version in (None, saved["version"]):
        with pytest.raises(ReservationDomainError) as conflict:
            daily_menu.save_daily_menu("Obsolete", version)
        assert conflict.value.code == "conflicto_concurrencia"
    assert daily_menu.get_daily_menu() == updated


def test_inactive_markdown_is_reused_without_duplicate_rows(menu_store):
    transaction, assets = menu_store
    saved = daily_menu.save_daily_menu("First", None)
    with transaction() as session:
        session.get(RestaurantResource, saved["id"]).enabled = False
    assert daily_menu.get_daily_menu() is None
    reused = daily_menu.save_daily_menu("New", None)
    assert reused["id"] == saved["id"]
    assert reused["enabled"] is True


def test_tenant_filter_does_not_read_or_overwrite_other_menu(menu_store):
    transaction, assets = menu_store
    saved = daily_menu.save_daily_menu("Our menu", None)
    with transaction() as session:
        session.add(RestaurantResource(
            restaurant_id="another-restaurant", resource_type="context_document",
            object_path=daily_menu.MENU_PATH, enabled=True, sha256="a" * 64,
        ))
    assert daily_menu.get_daily_menu() == saved
    daily_menu.save_daily_menu("Updated", saved["version"])
    with transaction() as session:
        rows = session.execute(select(RestaurantResource).execution_options(skip_tenant_scope=True)).scalars().all()
        other = next(row for row in rows if row.restaurant_id == "another-restaurant")
        assert other.sha256 == "a" * 64 and other.enabled is True


@pytest.mark.parametrize("existing_markdown", [False, True])
def test_commit_failure_restores_storage_and_manifest(menu_store, monkeypatch, existing_markdown):
    transaction, assets = menu_store
    original = (daily_menu.save_daily_menu("Before", None) if existing_markdown
                else documents.create_document("menu_del_dia.txt", "Before"))

    @contextmanager
    def failed_commit():
        with transaction() as session:
            yield session
            raise RuntimeError("commit failed")

    monkeypatch.setattr(daily_menu, "get_db_session", failed_commit)
    with pytest.raises(RuntimeError, match="commit failed"):
        daily_menu.save_daily_menu("After", original["version"])
    monkeypatch.setattr(daily_menu, "get_db_session", transaction)
    assert daily_menu.get_daily_menu() == original
    if existing_markdown:
        assert assets.joinpath(daily_menu.MENU_PATH).read_text("utf-8") == "Before"
    else:
        assert not assets.joinpath(daily_menu.MENU_PATH).exists()
        assert assets.joinpath(daily_menu.LEGACY_PATH).read_text("utf-8") == "Before"


def test_upload_failure_preserves_legacy(menu_store, monkeypatch):
    original = documents.create_document("menu_del_dia.txt", "Before")

    def failed_write(*args, **kwargs):
        raise RuntimeError("upload failed")

    monkeypatch.setattr(documents, "_write", failed_write)
    with pytest.raises(RuntimeError):
        daily_menu.save_daily_menu("After", original["version"])
    assert daily_menu.get_daily_menu() == original


def test_postgresql_serializes_concurrent_creates(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(Config, "RESTAURANT_ASSETS_DIR", str(tmp_path))
    db_session.query(RestaurantResource).filter(
        RestaurantResource.restaurant_id == Config.RESTAURANT_ID,
        RestaurantResource.object_path.in_((daily_menu.MENU_PATH, daily_menu.LEGACY_PATH)),
    ).delete(synchronize_session=False)
    db_session.commit()

    def save(content):
        try:
            return daily_menu.save_daily_menu(content, None)["content"]
        except ReservationDomainError as error:
            return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(save, ("First", "Second")))
    assert results.count("conflicto_concurrencia") == 1
    assert daily_menu.get_daily_menu()["content"] in ("First", "Second")

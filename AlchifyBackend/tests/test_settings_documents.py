from contextlib import contextmanager

import pytest

from alchify.config import Config
from alchify.core.prompts import crear_system_prompt
from alchify.reservations.domain import ReservationDomainError
from alchify.restaurant import documents

_current_documents_context = documents.current_documents_context


class _Result:
    def __init__(self, rows):
        self.rows = rows

    def scalars(self):
        return self

    def all(self):
        return list(self.rows)

    def scalar_one_or_none(self):
        return self.rows[0] if self.rows else None


class _Session:
    def __init__(self):
        self.rows = []

    def execute(self, _query):
        return _Result(self.rows)

    def add(self, row):
        row.id = len(self.rows) + 1
        self.rows.append(row)

    def flush(self):
        pass

    def delete(self, row):
        self.rows.remove(row)


def test_document_lifecycle_updates_new_conversation_context(tmp_path, monkeypatch):
    session = _Session()

    @contextmanager
    def fake_session():
        yield session

    monkeypatch.setattr(Config, "RESTAURANT_ASSETS_DIR", str(tmp_path))
    monkeypatch.setattr(documents, "get_db_session", fake_session)
    monkeypatch.setattr(documents, "current_documents_context", _current_documents_context)
    monkeypatch.setattr(documents, "_cache_key", None)
    monkeypatch.setattr(documents, "_cache_text", "")

    created = documents.create_document("menu_del_dia.txt", "Fabada\nPrecio: 18 €")
    assert created["object_path"] == "context/menu_del_dia.txt"
    assert documents.current_documents_context() == "Fabada\nPrecio: 18 €"
    assert documents.get_document(created["id"])["version"] == created["version"]

    updated = documents.update_document(created["id"], "Ensalada\nPrecio: 18 €", created["version"])
    assert documents.current_documents_context() == "Ensalada\nPrecio: 18 €"
    prompt = crear_system_prompt("carta anterior", "")
    assert "Ensalada" in prompt
    assert "carta anterior" not in prompt
    with pytest.raises(ReservationDomainError) as conflict:
        documents.update_document(created["id"], "Texto obsoleto", created["version"])
    assert conflict.value.code == "conflicto_concurrencia"

    documents.delete_document(created["id"], updated["version"])
    assert documents.current_documents_context() == ""
    assert not (tmp_path / "context" / "menu_del_dia.txt").exists()


def test_document_name_cannot_escape_context(tmp_path, monkeypatch):
    monkeypatch.setattr(Config, "RESTAURANT_ASSETS_DIR", str(tmp_path))
    with pytest.raises(ReservationDomainError) as invalid:
        documents.create_document("../system.txt", "Texto")
    assert invalid.value.code == "documento_invalido"

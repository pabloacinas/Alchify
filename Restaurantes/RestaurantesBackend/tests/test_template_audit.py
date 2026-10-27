import pytest

from alchify.messaging.template_contracts import TEMPLATE_FIELDS, RESERVATION_TEMPLATE, audit_template, template_keys
from scripts.audit_whatsapp_templates import audit_configured_templates


@pytest.mark.parametrize("setting", TEMPLATE_FIELDS)
def test_auditoria_cubre_cuerpo_y_ejemplos_de_los_ocho_contratos(setting):
    keys = template_keys(setting)
    content = {"types": {"twilio/text": {"body": " ".join("{{" + key + "}}" for key in sorted(keys))}},
               "variables": {key: "ejemplo" for key in keys}}
    assert audit_template(setting, content) == []
    content["types"]["twilio/text"]["body"] += " {{99}}"
    assert audit_template(setting, content)


def test_auditoria_detecta_sid_antiguo_de_siete_variables():
    content = {"types": {"twilio/text": {"body": " ".join("{{" + str(i) + "}}" for i in range(1, 8))}},
               "variables": {str(i): "ejemplo" for i in range(1, 8)}}
    assert len(audit_template(RESERVATION_TEMPLATE, content)) == 2


def test_auditoria_no_confunde_sid_ausente_con_plantilla_validada():
    requested = []
    def fetch(sid):
        requested.append(sid)
        raise RuntimeError("no imprimir credenciales")
    rows = audit_configured_templates({RESERVATION_TEMPLATE: "HXtest"}, fetch)
    assert requested == ["HXtest"]
    assert rows[0]["status"] == "error"
    assert rows[0]["error"] == "RuntimeError"
    assert all(row["status"] == "missing" for row in rows[1:])

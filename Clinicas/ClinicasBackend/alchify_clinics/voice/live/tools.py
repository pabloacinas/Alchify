from google.genai import types


def obtener_herramientas_live():
    defs = []

    def tool(name, description, properties=None, required=None):
        defs.append(
            types.FunctionDeclaration(
                name=name,
                description=description,
                parameters={
                    "type": "OBJECT",
                    "properties": properties or {},
                    "required": required or [],
                },
            )
        )

    string = lambda description: {"type": "STRING", "description": description}
    day = string("Fecha YYYY-MM-DD. Aclara cualquier ambigüedad antes de usarla.")
    hour = string("Hora HH:MM.")
    identity = {
        "type": "INTEGER",
        "description": "Identificador obtenido al consultar las citas del paciente.",
    }
    tool("consultar_hora_actual", "Consultar el instante actual.")
    tool(
        "comprobar_disponibilidad",
        "Consultar huecos en la agenda.",
        {"fecha": day},
        ["fecha"],
    )
    tool("consultar_cita", "Consultar exclusivamente citas del teléfono identificado.")
    tool(
        "preparar_cita",
        "Preparar una cita y pedir confirmación posterior.",
        {"fecha": day, "hora": hour, "nombre": string("Nombre del paciente")},
        ["fecha", "hora", "nombre"],
    )
    tool(
        "preparar_modificacion",
        "Preparar un cambio de cita.",
        {
            "id": identity,
            "codigo": string(
                "Código literal indicado por el paciente, obligatorio si tiene varias citas."
            ),
            "fecha": day,
            "hora": hour,
        },
        ["id", "fecha", "hora"],
    )
    tool(
        "preparar_cancelacion",
        "Preparar una cancelación.",
        {"id": identity, "codigo": string("Código literal si hay varias citas.")},
        ["id"],
    )
    for name in ("confirmar_cita", "confirmar_modificacion", "confirmar_cancelacion"):
        tool(
            name,
            "Ejecutar únicamente tras confirmación explícita del paciente en un turno posterior.",
            {
                "propuesta_id": string("ID devuelto por preparar."),
                "confirmacion": {
                    "type": "STRING",
                    "enum": ["si", "no", "ambigua"],
                    "description": "Interpreta si el paciente confirma explícitamente los datos resumidos en este turno.",
                },
            },
            ["propuesta_id", "confirmacion"],
        )
    tool("abandonar_gestion_cita", "Descartar propuesta pendiente.")
    tool(
        "solicitar_confirmacion_transferencia",
        "Ofrecer transferencia y pedir aceptación.",
    )
    tool(
        "transferir_a_recepcion",
        "Transferir tras aceptación explícita en un turno posterior.",
        {"confirmacion": {"type": "STRING", "enum": ["si", "no", "ambigua"]}},
        ["confirmacion"],
    )
    return [types.Tool(function_declarations=defs)]

from alchify_clinics.clinic.runtime import get_clinic_config


def cargar_contexto_clinica():
    c = get_clinic_config()
    return c.documents_context, str(c.schedule_periods)

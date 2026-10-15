"""Generalize the shared schema for multiple restaurants.

Revision ID: a2b3c4d5e6f7
Revises: f1a2b3c4d5e6
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a2b3c4d5e6f7"
down_revision: Union[str, None] = "f1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


LEGACY_TENANT_TABLES = (
    "ubicaciones",
    "mesas",
    "reservas",
    "reservas_mesas",
    "app_users",
    "refresh_sessions",
    "notification_events",
    "notification_reads",
    "push_settings",
    "push_subscriptions",
    "push_deliveries",
    "llamadas",
)

TENANT_TABLES = LEGACY_TENANT_TABLES + (
    "restaurant_schedule_periods",
    "restaurant_schedule_exceptions",
    "restaurant_resources",
)


def _drop_constraint_if_exists(table: str, name: str) -> None:
    op.execute(
        sa.text(
            f"""
            DO $$ BEGIN
              IF EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conname = '{name}' AND conrelid = '{table}'::regclass
              ) THEN
                ALTER TABLE {table} DROP CONSTRAINT {name};
              END IF;
            END $$;
            """
        )
    )


def _drop_index_if_exists(name: str) -> None:
    op.execute(sa.text(f"DROP INDEX IF EXISTS {name}"))


def upgrade() -> None:
    op.create_table(
        "restaurantes",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("assistant_name", sa.String(length=80), nullable=False),
        sa.Column("timezone", sa.String(length=64), server_default="Europe/Madrid", nullable=False),
        sa.Column("language", sa.String(length=16), server_default="es-ES", nullable=False),
        sa.Column("reservation_duration_minutes", sa.Integer(), server_default="60", nullable=False),
        sa.Column("max_party_size", sa.Integer(), server_default="40", nullable=False),
        sa.Column("contact_email", sa.String(length=255), nullable=False),
        sa.Column("initial_greeting", sa.Text(), nullable=False),
        sa.Column("reservation_farewell", sa.Text(), nullable=False),
        sa.Column("phone_reservation_farewell", sa.Text(), nullable=False),
        sa.Column("sms_reservation_template", sa.Text(), nullable=False),
        sa.Column("sms_cancellation_message", sa.Text(), nullable=False),
        sa.Column("whatsapp_reservation_template", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("reservation_duration_minutes > 0", name="restaurants_duration_check"),
        sa.CheckConstraint("max_party_size > 0", name="restaurants_party_size_check"),
        sa.PrimaryKeyConstraint("id"),
    )
    restaurants = sa.table(
        "restaurantes",
        sa.column("id", sa.String), sa.column("name", sa.String),
        sa.column("assistant_name", sa.String), sa.column("contact_email", sa.String),
        sa.column("initial_greeting", sa.Text), sa.column("reservation_farewell", sa.Text),
        sa.column("phone_reservation_farewell", sa.Text),
        sa.column("sms_reservation_template", sa.Text),
        sa.column("sms_cancellation_message", sa.Text),
        sa.column("whatsapp_reservation_template", sa.Text),
    )
    op.bulk_insert(restaurants, [{
        "id": "alchi-burger",
        "name": "Alchi Burger",
        "assistant_name": "Alchi",
        "contact_email": "admin@alchify.co",
        "initial_greeting": "¡Hola! Bienvenido a Alchi Burger, ¿En qué puedo ayudarle?",
        "reservation_farewell": "¡Muchas gracias por elegir Alchi Burger, hasta pronto!",
        "phone_reservation_farewell": "Estupendo, tu reserva queda confirmada. Te acabamos de enviar un resguardo y el código de reserva a tu teléfono. ¡Muchas gracias por elegir Alchi Burger y hasta pronto!",
        "sms_reservation_template": "Alchi Burger: Hola {nombre}. Tu mesa queda reservada el {fecha} a las {hora}, para {personas} personas en {ubicacion}. Codigo {codigo}.",
        "sms_cancellation_message": "Alchi Burger: Reserva de {nombre} cancelada.",
        "whatsapp_reservation_template": "🔥 ¡Reserva confirmada en Alchi Burger, {nombre}! Hemos reservado tu mesa para el {fecha} a las {hora} ({personas} pax) en {ubicacion}.\n\nTu código de reserva es: {codigo}.\n\nSi necesitas anularla, responde CANCELAR {codigo}.\n\n¡Nos vemos en Alchi Burger!",
    }])

    op.create_table(
        "restaurant_schedule_periods",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("restaurant_id", sa.String(length=64), nullable=False),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("period_type", sa.String(length=16), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.CheckConstraint("weekday BETWEEN 0 AND 6", name="schedule_period_weekday_check"),
        sa.CheckConstraint("period_type IN ('opening', 'kitchen')", name="schedule_period_type_check"),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurantes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("restaurant_id", "id", name="uq_schedule_period_restaurant_id"),
    )
    op.create_index("ix_schedule_period_restaurant_day", "restaurant_schedule_periods", ["restaurant_id", "weekday", "period_type"])
    op.create_table(
        "restaurant_schedule_exceptions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("restaurant_id", sa.String(length=64), nullable=False),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("period_type", sa.String(length=16), nullable=False),
        sa.Column("closed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=True),
        sa.Column("end_time", sa.Time(), nullable=True),
        sa.CheckConstraint("period_type IN ('opening', 'kitchen')", name="schedule_exception_type_check"),
        sa.CheckConstraint("closed OR (start_time IS NOT NULL AND end_time IS NOT NULL)", name="schedule_exception_values_check"),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurantes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("restaurant_id", "id", name="uq_schedule_exception_restaurant_id"),
    )
    op.create_index("ix_schedule_exception_restaurant_date", "restaurant_schedule_exceptions", ["restaurant_id", "service_date", "period_type"])
    op.create_table(
        "restaurant_resources",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("restaurant_id", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=32), nullable=False),
        sa.Column("object_path", sa.Text(), nullable=False),
        sa.Column("content_type", sa.String(length=120), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("required", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=True),
        sa.CheckConstraint("resource_type IN ('system_prompt', 'restaurant_instructions', 'context_document', 'greeting_audio')", name="restaurant_resource_type_check"),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurantes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("restaurant_id", "id", name="uq_restaurant_resource_restaurant_id"),
        sa.UniqueConstraint("restaurant_id", "resource_type", "object_path", name="uq_restaurant_resource_path"),
    )
    op.create_index("ix_restaurant_resource_loading", "restaurant_resources", ["restaurant_id", "enabled", "sort_order"])

    # Existing operational rows all belong to the initial restaurant.
    for table in LEGACY_TENANT_TABLES:
        op.add_column(table, sa.Column("restaurant_id", sa.String(length=64), nullable=True))
        op.execute(sa.text(f"UPDATE {table} SET restaurant_id = 'alchi-burger' WHERE restaurant_id IS NULL"))
        op.alter_column(table, "restaurant_id", nullable=False)
        op.create_foreign_key(
            f"fk_{table}_restaurant",
            table, "restaurantes", ["restaurant_id"], ["id"], ondelete="CASCADE",
        )

    # Location identifiers are tenant-local; introduce a surrogate DB key.
    op.add_column("ubicaciones", sa.Column("pk", sa.BigInteger(), sa.Identity(always=False), nullable=False))
    _drop_constraint_if_exists("mesas", "mesas_ubicacion_id_fkey")
    _drop_constraint_if_exists("reservas", "reservas_ubicacion_id_fkey")
    _drop_constraint_if_exists("ubicaciones", "ubicaciones_pkey")
    _drop_constraint_if_exists("ubicaciones", "ubicaciones_nombre_key")
    op.create_primary_key("ubicaciones_pkey", "ubicaciones", ["pk"])
    op.create_unique_constraint("uq_ubicaciones_restaurant_id", "ubicaciones", ["restaurant_id", "id"])
    op.create_unique_constraint("uq_ubicaciones_restaurant_nombre", "ubicaciones", ["restaurant_id", "nombre"])

    # Table numbers are also local to a restaurant.
    _drop_constraint_if_exists("reservas_mesas", "reservas_mesas_mesa_id_fkey")
    op.add_column("mesas", sa.Column("pk", sa.BigInteger(), sa.Identity(always=False), nullable=False))
    _drop_constraint_if_exists("mesas", "mesas_pkey")
    op.create_primary_key("mesas_pkey", "mesas", ["pk"])
    op.execute(sa.text("ALTER TABLE mesas ALTER COLUMN id DROP IDENTITY IF EXISTS"))
    op.execute(sa.text(
        """
        CREATE FUNCTION next_restaurant_table_id() RETURNS bigint
        LANGUAGE sql VOLATILE AS $$
          SELECT COALESCE(MAX(id), 0) + 1
          FROM mesas
          WHERE restaurant_id = current_setting('app.restaurant_id', true)
        $$
        """
    ))
    op.execute(sa.text("ALTER TABLE mesas ALTER COLUMN id SET DEFAULT next_restaurant_table_id()"))

    # Parent composite keys used by every tenant-safe relation.
    for table in ("mesas", "reservas", "app_users", "refresh_sessions", "notification_events", "push_subscriptions", "push_deliveries", "llamadas"):
        op.create_unique_constraint(f"uq_{table}_restaurant_id", table, ["restaurant_id", "id"])

    # Replace old cross-table foreign keys and globally-scoped uniqueness.
    _drop_constraint_if_exists("reservas", "reservas_codigo_confirmacion_key")
    _drop_constraint_if_exists("app_users", "app_users_username_key")
    _drop_constraint_if_exists("notification_events", "notification_events_dedup_key_key")
    op.create_unique_constraint("uq_reservas_restaurant_codigo", "reservas", ["restaurant_id", "codigo_confirmacion"])
    op.create_unique_constraint("uq_app_users_restaurant_username", "app_users", ["restaurant_id", "username"])
    op.create_unique_constraint("uq_notification_events_restaurant_dedup", "notification_events", ["restaurant_id", "dedup_key"])
    op.create_foreign_key("fk_mesas_restaurant_ubicacion", "mesas", "ubicaciones", ["restaurant_id", "ubicacion_id"], ["restaurant_id", "id"])
    op.create_foreign_key("fk_reservas_restaurant_ubicacion", "reservas", "ubicaciones", ["restaurant_id", "ubicacion_id"], ["restaurant_id", "id"])

    _drop_constraint_if_exists("reservas_mesas", "reservas_mesas_reserva_id_fkey")
    _drop_constraint_if_exists("reservas_mesas", "reservas_mesas_mesa_id_fkey")
    _drop_constraint_if_exists("reservas_mesas", "reservas_mesas_pkey")
    _drop_constraint_if_exists("reservas_mesas", "uq_mesas_sin_solapamiento")
    op.create_primary_key("reservas_mesas_pkey", "reservas_mesas", ["restaurant_id", "reserva_id", "mesa_id"])
    op.create_foreign_key("fk_reservas_mesas_restaurant_reserva", "reservas_mesas", "reservas", ["restaurant_id", "reserva_id"], ["restaurant_id", "id"], ondelete="CASCADE")
    op.create_foreign_key("fk_reservas_mesas_restaurant_mesa", "reservas_mesas", "mesas", ["restaurant_id", "mesa_id"], ["restaurant_id", "id"])
    op.execute(sa.text("ALTER TABLE reservas_mesas ADD CONSTRAINT uq_mesas_sin_solapamiento EXCLUDE USING gist (restaurant_id WITH =, mesa_id WITH =, periodo WITH &&)"))

    replacements = (
        ("refresh_sessions", "refresh_sessions_user_id_fkey", "fk_refresh_sessions_restaurant_user", "app_users", "user_id", "id", "CASCADE"),
        ("notification_events", "notification_events_reservation_id_fkey", "fk_notification_events_restaurant_reservation", "reservas", "reservation_id", "id", None),
        ("notification_reads", "notification_reads_event_id_fkey", "fk_notification_reads_restaurant_event", "notification_events", "event_id", "id", "CASCADE"),
        ("notification_reads", "notification_reads_user_id_fkey", "fk_notification_reads_restaurant_user", "app_users", "user_id", "id", "CASCADE"),
        ("push_settings", "push_settings_user_id_fkey", "fk_push_settings_restaurant_user", "app_users", "user_id", "id", "CASCADE"),
        ("push_subscriptions", "push_subscriptions_user_id_fkey", "fk_push_subscriptions_restaurant_user", "app_users", "user_id", "id", "CASCADE"),
        ("push_deliveries", "push_deliveries_event_id_fkey", "fk_push_deliveries_restaurant_event", "notification_events", "event_id", "id", "CASCADE"),
        ("push_deliveries", "push_deliveries_subscription_id_fkey", "fk_push_deliveries_restaurant_subscription", "push_subscriptions", "subscription_id", "id", "CASCADE"),
        ("llamadas", "fk_llamadas_reserva_id", "fk_llamadas_restaurant_reserva", "reservas", "reserva_id", "id", None),
    )
    for table, old, new, parent, local, remote, ondelete in replacements:
        _drop_constraint_if_exists(table, old)
        op.create_foreign_key(new, table, parent, ["restaurant_id", local], ["restaurant_id", remote], ondelete=ondelete)

    _drop_constraint_if_exists("notification_reads", "notification_reads_pkey")
    op.create_primary_key("notification_reads_pkey", "notification_reads", ["restaurant_id", "event_id", "user_id"])
    op.create_unique_constraint("uq_push_settings_restaurant_user", "push_settings", ["restaurant_id", "user_id"])
    _drop_constraint_if_exists("push_subscriptions", "uq_push_subscriptions_user_endpoint")
    op.create_unique_constraint("uq_push_subscriptions_user_endpoint", "push_subscriptions", ["restaurant_id", "user_id", "endpoint"])
    _drop_constraint_if_exists("push_deliveries", "uq_push_deliveries_event_subscription")
    op.create_unique_constraint("uq_push_deliveries_event_subscription", "push_deliveries", ["restaurant_id", "event_id", "subscription_id"])

    # Replace lookup indexes so every access path starts with the tenant.
    index_specs = {
        "ix_mesas_ubicacion_activa": ("mesas", ["restaurant_id", "ubicacion_id", "activa"]),
        "ix_reservas_busqueda_telefono": ("reservas", ["restaurant_id", "telefono_normalizado", "estado", "inicio"]),
        "ix_reservas_busqueda_estado": ("reservas", ["restaurant_id", "estado", "inicio"]),
        "ix_reservas_nombre": ("reservas", ["restaurant_id", "nombre"]),
        "ix_refresh_sessions_user_active": ("refresh_sessions", ["restaurant_id", "user_id", "expires_at", "revoked_at"]),
        "ix_notification_events_created": ("notification_events", ["restaurant_id", "created_at", "id"]),
        "ix_notification_events_reservation": ("notification_events", ["restaurant_id", "reservation_id"]),
        "ix_push_subscriptions_active": ("push_subscriptions", ["restaurant_id", "active", "platform"]),
        "ix_push_deliveries_due": ("push_deliveries", ["restaurant_id", "status", "next_attempt_at"]),
        "ix_llamadas_telefono_inicio": ("llamadas", ["restaurant_id", "telefono", "iniciada_en"]),
        "ix_llamadas_reserva_id": ("llamadas", ["restaurant_id", "reserva_id"]),
    }
    for name, (table, columns) in index_specs.items():
        _drop_index_if_exists(name)
        op.create_index(name, table, columns)

    # Preserve Alchi Burger's current weekly schedule and resource contract.
    for weekday in range(2, 7):
        for period_type, start, end in (
            ("opening", "10:00", "17:00"), ("opening", "19:00", "00:00"),
            ("kitchen", "13:00", "15:30"), ("kitchen", "20:30", "23:00"),
        ):
            op.execute(sa.text(
                "INSERT INTO restaurant_schedule_periods (restaurant_id, weekday, period_type, start_time, end_time) "
                "VALUES ('alchi-burger', :weekday, :period_type, CAST(:start AS time), CAST(:end AS time))"
            ).bindparams(weekday=weekday, period_type=period_type, start=start, end=end))
    for resource_type, path, required, order in (
        ("system_prompt", "prompts/system.md", True, 0),
        ("restaurant_instructions", "instructions/restaurant.md", False, 10),
        ("context_document", "context/carta.pdf", True, 20),
        ("context_document", "context/horario.pdf", False, 30),
        ("greeting_audio", "audio/greeting.wav", True, 40),
    ):
        op.execute(sa.text(
            "INSERT INTO restaurant_resources (restaurant_id, resource_type, object_path, required, sort_order) "
            "VALUES ('alchi-burger', :resource_type, :path, :required, :sort_order)"
        ).bindparams(resource_type=resource_type, path=path, required=required, sort_order=order))

def downgrade() -> None:
    raise RuntimeError(
        "La migración multi-restaurante requiere restaurar el backup previo; "
        "no admite downgrade automático seguro."
    )

-- Alta idempotente de Caprichos Oviedo y Caprichos Salinas.
-- Antes de ejecutar, sustituye $argon2id$v=19$m=65536,t=3,p=4$X/o7+SZVefyloiWZzKf/JQ$KmnpWYRx87bdYPLt4t+1JxXN5K24Nq55jzP2qAHhXaU y
-- $argon2id$v=19$m=65536,t=3,p=4$X/o7+SZVefyloiWZzKf/JQ$KmnpWYRx87bdYPLt4t+1JxXN5K24Nq55jzP2qAHhXaU por hashes Argon2 generados con
-- alchify.auth.security.hash_password.

--Contraseña para ambos usuarios: "Caprichos_2026"

BEGIN;

DO $$
BEGIN
    IF left('$argon2id$v=19$m=65536,t=3,p=4$X/o7+SZVefyloiWZzKf/JQ$KmnpWYRx87bdYPLt4t+1JxXN5K24Nq55jzP2qAHhXaU', 2) = '__'
       OR left('$argon2id$v=19$m=65536,t=3,p=4$X/o7+SZVefyloiWZzKf/JQ$KmnpWYRx87bdYPLt4t+1JxXN5K24Nq55jzP2qAHhXaU', 2) = '__' THEN
        RAISE EXCEPTION 'Genera y sustituye los dos hashes de contraseña antes de ejecutar este SQL';
    END IF;
END
$$;

INSERT INTO restaurantes (
    id, name, assistant_name, timezone, language,
    reservation_duration_minutes, max_party_size, contact_email,
    initial_greeting, reservation_farewell, phone_reservation_farewell,
    sms_reservation_template, sms_cancellation_message,
    whatsapp_reservation_template, active, updated_at
) VALUES
(
    'caprichos-oviedo', 'Caprichos Oviedo', 'Alchi', 'Europe/Madrid', 'es-ES',
    90, 20, 'admin@alchify.co',
    'Hola, soy Alchi, el asistente virtual de la vinoteca y hamburguesería Caprichos. ¿En qué puedo ayudarle?',
    'Muchas gracias por elegir Caprichos Oviedo. Hasta pronto.',
    'Tu reserva queda confirmada. Te hemos enviado el resguardo y el código de reserva. Muchas gracias por elegir Caprichos Oviedo.',
    'Caprichos Oviedo: Hola {nombre}. Tu mesa queda reservada el {fecha} a las {hora}, para {personas} personas en {ubicacion}. Código {codigo}.',
    'Caprichos Oviedo: reserva de {nombre} cancelada.',
    'Reserva confirmada en Caprichos Oviedo para {nombre}: {fecha} a las {hora}, {personas} personas, zona {ubicacion}. Código {codigo}.',
    true, now()
),
(
    'caprichos-salinas', 'Caprichos Salinas', 'Alchi', 'Europe/Madrid', 'es-ES',
    90, 40, 'admin@alchify.co',
    'Hola, soy Alchi, el asistente virtual de la vinoteca y hamburguesería Caprichos. ¿En qué puedo ayudarle?',
    'Muchas gracias por elegir Caprichos Salinas. Hasta pronto.',
    'Tu reserva queda confirmada. Te hemos enviado el resguardo y el código de reserva. Muchas gracias por elegir Caprichos Salinas.',
    'Caprichos Salinas: Hola {nombre}. Tu mesa queda reservada el {fecha} a las {hora}, para {personas} personas en {ubicacion}. Código {codigo}.',
    'Caprichos Salinas: reserva de {nombre} cancelada.',
    'Reserva confirmada en Caprichos Salinas para {nombre}: {fecha} a las {hora}, {personas} personas, zona {ubicacion}. Código {codigo}.',
    true, now()
)
ON CONFLICT (id) DO UPDATE SET
    name = EXCLUDED.name,
    assistant_name = EXCLUDED.assistant_name,
    timezone = EXCLUDED.timezone,
    language = EXCLUDED.language,
    reservation_duration_minutes = EXCLUDED.reservation_duration_minutes,
    max_party_size = EXCLUDED.max_party_size,
    contact_email = EXCLUDED.contact_email,
    initial_greeting = EXCLUDED.initial_greeting,
    reservation_farewell = EXCLUDED.reservation_farewell,
    phone_reservation_farewell = EXCLUDED.phone_reservation_farewell,
    sms_reservation_template = EXCLUDED.sms_reservation_template,
    sms_cancellation_message = EXCLUDED.sms_cancellation_message,
    whatsapp_reservation_template = EXCLUDED.whatsapp_reservation_template,
    active = EXCLUDED.active,
    updated_at = now();

INSERT INTO ubicaciones (restaurant_id, id, nombre) VALUES
    ('caprichos-oviedo', 'comedor', 'Comedor'),
    ('caprichos-oviedo', 'terraza', 'Terraza'),
    ('caprichos-salinas', 'comedor-1', 'Comedor Interior'),
    ('caprichos-salinas', 'comedor-2', 'Comedor Exterior'),
    ('caprichos-salinas', 'terraza', 'Terraza')
ON CONFLICT (restaurant_id, id) DO UPDATE SET nombre = EXCLUDED.nombre;

-- Oviedo: cinco mesas de cuatro plazas por zona (20 + 20).
INSERT INTO mesas (restaurant_id, id, ubicacion_id, capacidad, activa) VALUES
    ('caprichos-oviedo', 1, 'comedor', 4, true),
    ('caprichos-oviedo', 2, 'comedor', 4, true),
    ('caprichos-oviedo', 3, 'comedor', 4, true),
    ('caprichos-oviedo', 4, 'comedor', 4, true),
    ('caprichos-oviedo', 5, 'comedor', 4, true),
    ('caprichos-oviedo', 6, 'terraza', 4, true),
    ('caprichos-oviedo', 7, 'terraza', 4, true),
    ('caprichos-oviedo', 8, 'terraza', 4, true),
    ('caprichos-oviedo', 9, 'terraza', 4, true),
    ('caprichos-oviedo', 10, 'terraza', 4, true)
ON CONFLICT (restaurant_id, id) DO UPDATE SET
    ubicacion_id = EXCLUDED.ubicacion_id,
    capacidad = EXCLUDED.capacidad,
    activa = EXCLUDED.activa;

-- Salinas: 20 plazas en cada comedor y 40 en terraza.
INSERT INTO mesas (restaurant_id, id, ubicacion_id, capacidad, activa) VALUES
    ('caprichos-salinas', 1, 'comedor-1', 4, true),
    ('caprichos-salinas', 2, 'comedor-1', 4, true),
    ('caprichos-salinas', 3, 'comedor-1', 4, true),
    ('caprichos-salinas', 4, 'comedor-1', 4, true),
    ('caprichos-salinas', 5, 'comedor-1', 4, true),
    ('caprichos-salinas', 6, 'comedor-2', 4, true),
    ('caprichos-salinas', 7, 'comedor-2', 4, true),
    ('caprichos-salinas', 8, 'comedor-2', 4, true),
    ('caprichos-salinas', 9, 'comedor-2', 4, true),
    ('caprichos-salinas', 10, 'comedor-2', 4, true),
    ('caprichos-salinas', 11, 'terraza', 4, true),
    ('caprichos-salinas', 12, 'terraza', 4, true),
    ('caprichos-salinas', 13, 'terraza', 4, true),
    ('caprichos-salinas', 14, 'terraza', 4, true),
    ('caprichos-salinas', 15, 'terraza', 4, true),
    ('caprichos-salinas', 16, 'terraza', 4, true),
    ('caprichos-salinas', 17, 'terraza', 4, true),
    ('caprichos-salinas', 18, 'terraza', 4, true),
    ('caprichos-salinas', 19, 'terraza', 4, true),
    ('caprichos-salinas', 20, 'terraza', 4, true)
ON CONFLICT (restaurant_id, id) DO UPDATE SET
    ubicacion_id = EXCLUDED.ubicacion_id,
    capacidad = EXCLUDED.capacidad,
    activa = EXCLUDED.activa;

DELETE FROM restaurant_schedule_exceptions
WHERE restaurant_id IN ('caprichos-oviedo', 'caprichos-salinas');
DELETE FROM restaurant_schedule_periods
WHERE restaurant_id IN ('caprichos-oviedo', 'caprichos-salinas');

-- Al no disponer de un horario de cocina distinto, se usa provisionalmente
-- el horario publicado tanto para apertura como para reservas.
INSERT INTO restaurant_schedule_periods
    (restaurant_id, weekday, period_type, start_time, end_time)
SELECT 'caprichos-oviedo', h.weekday, kind.period_type, h.start_time, h.end_time
FROM (VALUES
    (0, time '09:30', time '00:00'), (1, time '09:30', time '00:00'),
    (2, time '09:30', time '00:00'), (3, time '09:30', time '00:00'),
    (4, time '09:30', time '00:00'), (5, time '09:30', time '00:00'),
    (6, time '12:00', time '16:00')
) AS h(weekday, start_time, end_time)
CROSS JOIN (VALUES ('opening'), ('kitchen')) AS kind(period_type);

INSERT INTO restaurant_schedule_periods
    (restaurant_id, weekday, period_type, start_time, end_time)
SELECT 'caprichos-salinas', h.weekday, kind.period_type, h.start_time, h.end_time
FROM (VALUES
    (0, time '12:00', time '23:00'), (1, time '12:00', time '23:00'),
    (2, time '12:00', time '23:00'), (3, time '12:00', time '23:00'),
    (4, time '12:00', time '00:00'), (5, time '12:00', time '00:00'),
    (6, time '12:00', time '23:00')
) AS h(weekday, start_time, end_time)
CROSS JOIN (VALUES ('opening'), ('kitchen')) AS kind(period_type);

DELETE FROM restaurant_resources
WHERE restaurant_id IN ('caprichos-oviedo', 'caprichos-salinas');

INSERT INTO restaurant_resources
    (restaurant_id, resource_type, object_path, content_type, sort_order, required, enabled)
SELECT restaurant_id, resource_type, object_path, content_type, sort_order, required, true
FROM (VALUES
    ('caprichos-oviedo', 'system_prompt', 'prompts/system.md', 'text/markdown', 10, true),
    ('caprichos-oviedo', 'restaurant_instructions', 'instructions/restaurant.md', 'text/markdown', 20, true),
    ('caprichos-oviedo', 'context_document', 'context/caprichos.md', 'text/markdown', 30, true),
    ('caprichos-oviedo', 'context_document', 'context/carta.md', 'text/markdown', 40, true),
    ('caprichos-oviedo', 'context_document', 'context/horario.md', 'text/markdown', 50, true),
    ('caprichos-oviedo', 'greeting_audio', 'audio/greeting.wav', 'audio/wav', 60, true),
    ('caprichos-salinas', 'system_prompt', 'prompts/system.md', 'text/markdown', 10, true),
    ('caprichos-salinas', 'restaurant_instructions', 'instructions/restaurant.md', 'text/markdown', 20, true),
    ('caprichos-salinas', 'context_document', 'context/caprichos.md', 'text/markdown', 30, true),
    ('caprichos-salinas', 'context_document', 'context/carta.md', 'text/markdown', 40, true),
    ('caprichos-salinas', 'context_document', 'context/horario.md', 'text/markdown', 50, true),
    ('caprichos-salinas', 'greeting_audio', 'audio/greeting.wav', 'audio/wav', 60, true)
) AS resource_data(
    restaurant_id, resource_type, object_path, content_type, sort_order, required
);

INSERT INTO app_users (restaurant_id, username, password_hash, active)
VALUES
    ('caprichos-oviedo', 'caprichos-oviedo', '$argon2id$v=19$m=65536,t=3,p=4$X/o7+SZVefyloiWZzKf/JQ$KmnpWYRx87bdYPLt4t+1JxXN5K24Nq55jzP2qAHhXaU', true),
    ('caprichos-salinas', 'caprichos-salinas', '$argon2id$v=19$m=65536,t=3,p=4$X/o7+SZVefyloiWZzKf/JQ$KmnpWYRx87bdYPLt4t+1JxXN5K24Nq55jzP2qAHhXaU', true)
ON CONFLICT (restaurant_id, username) DO UPDATE SET
    password_hash = EXCLUDED.password_hash,
    active = true,
    failed_login_attempts = 0,
    locked_until = NULL,
    updated_at = now();

COMMIT;

-- Control posterior: deben aparecer dos restaurantes. Oviedo tendrá dos zonas,
-- diez mesas, catorce periodos, seis recursos y un usuario; Salinas tendrá tres
-- zonas, veinte mesas, catorce periodos, seis recursos y un usuario.
SELECT r.id,
       count(DISTINCT u.pk) AS zonas,
       count(DISTINCT m.pk) AS mesas,
       count(DISTINCT sp.id) AS periodos,
       count(DISTINCT rr.id) AS recursos,
       count(DISTINCT au.id) AS usuarios
FROM restaurantes r
LEFT JOIN ubicaciones u ON u.restaurant_id = r.id
LEFT JOIN mesas m ON m.restaurant_id = r.id
LEFT JOIN restaurant_schedule_periods sp ON sp.restaurant_id = r.id
LEFT JOIN restaurant_resources rr ON rr.restaurant_id = r.id
LEFT JOIN app_users au ON au.restaurant_id = r.id
WHERE r.id IN ('caprichos-oviedo', 'caprichos-salinas')
GROUP BY r.id
ORDER BY r.id;

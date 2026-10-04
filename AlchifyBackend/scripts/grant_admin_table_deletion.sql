-- Ejecutar con psql como propietario de reservas_mesas:
--   psql ... -v admin_role='alchify-admin-vercel@alchify.iam' -f scripts/grant_admin_table_deletion.sql
-- El administrador elimina asignaciones antes de borrar mesas, en la misma
-- transacción que conserva los snapshots en admin_audit_log.
BEGIN;
GRANT SELECT, DELETE ON TABLE public.reservas_mesas TO :"admin_role";
COMMIT;

SELECT has_table_privilege(:'admin_role', 'public.reservas_mesas', 'SELECT') AS can_read,
       has_table_privilege(:'admin_role', 'public.reservas_mesas', 'DELETE') AS can_delete;

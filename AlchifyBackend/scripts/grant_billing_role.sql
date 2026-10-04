-- Ejecutar como propietario después de Alembic:
-- psql -v billing_role=NOMBRE_DEL_ROL -f scripts/grant_billing_role.sql
-- Repetir para el administrador y, si hace falta, el backend.
-- No cambia datos ni altera los permisos append-only existentes de auditoría.
GRANT USAGE ON SCHEMA public TO :"billing_role";
GRANT SELECT, INSERT, UPDATE ON TABLE public.billing_payment_operations,
  public.billing_cycles, public.billing_invoices, public.billing_stripe_events TO :"billing_role";
GRANT USAGE, SELECT ON SEQUENCE public.billing_cycles_id_seq TO :"billing_role";

-- Administrative database ownership only. Run as Cloud SQL owner on alchify_clinics.
-- No restaurant schema, roles or data are changed.
DO $$ BEGIN
  IF current_database() <> 'alchify_clinics' THEN
    RAISE EXCEPTION 'Connect to the clinics database only';
  END IF;
END $$;
ALTER DATABASE alchify_clinics OWNER TO alchify_clinics_runtime;
GRANT USAGE, CREATE ON SCHEMA public TO alchify_clinics_runtime;

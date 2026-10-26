# Clinics backend instructions
Read README.md and docs before edits. This package is independent of restaurants.
- Tenant comes only from CLINIC_ID. Preserve ORM guards, explicit filters and composite foreign keys.
- Alembic is the only DDL authority. EXPECTED_SCHEMA_REVISION must match head.
- Never regenerate the frozen initial migration after it is released; add a new revision.
- Preserve the common voice, audio-turn, billing, notification and provider contracts when adapting appointments.
- Do not import restaurant code or connect to its database. Do not copy customer data or secrets.
- Run python -m pytest -q. Integration tests require local TEST_DATABASE_URL with test/pytest in the database name.
- Unit/integration verification must not call paid providers. Real Twilio/Gemini tests and cloud deployments require an explicit request.
- Production deployment uses the separate manual deploy-clinics.yml workflow. Stripe stays disconnected until a clinics payment owner is implemented.

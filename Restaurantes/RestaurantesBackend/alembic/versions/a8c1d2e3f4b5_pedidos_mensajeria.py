"""Outbox tipada, respuestas de pedidos y reconciliación de intentos."""
from alembic import op
import sqlalchemy as sa
revision = "a8c1d2e3f4b5"
down_revision = "f7b0c1d2e3a4"
branch_labels = depends_on = None


def upgrade():
    op.create_unique_constraint('uq_whatsapp_chat_session_tenant_id','whatsapp_chat_sessions',['restaurant_id','id'])
    op.alter_column('message_deliveries','event_id',nullable=True)
    op.add_column('message_deliveries',sa.Column('chat_session_id',sa.BigInteger(),nullable=True))
    op.add_column('message_deliveries',sa.Column('dedup_key',sa.String(200),nullable=True))
    op.add_column('message_deliveries',sa.Column('provider_status',sa.String(32),nullable=True))
    op.create_unique_constraint('uq_message_deliveries_dedup','message_deliveries',['restaurant_id','dedup_key'])
    op.create_foreign_key('fk_message_deliveries_chat','message_deliveries','whatsapp_chat_sessions',['restaurant_id','chat_session_id'],['restaurant_id','id'],ondelete='CASCADE')
    op.create_check_constraint('message_deliveries_owner','message_deliveries','event_id IS NOT NULL OR chat_session_id IS NOT NULL')
    op.drop_constraint('message_deliveries_status_check','message_deliveries',type_='check')
    op.create_check_constraint('message_deliveries_status_check','message_deliveries',"status IN ('pending','retry','sent','dead','sending','uncertain','superseded')")


def downgrade():
    op.execute("DO $$ BEGIN IF EXISTS (SELECT 1 FROM message_deliveries WHERE dedup_key IS NOT NULL) THEN RAISE EXCEPTION 'Existen entregas de pedidos'; END IF; END $$")
    op.drop_constraint('message_deliveries_owner','message_deliveries',type_='check')
    op.drop_constraint('fk_message_deliveries_chat','message_deliveries',type_='foreignkey')
    op.drop_constraint('uq_message_deliveries_dedup','message_deliveries',type_='unique')
    for name in ['chat_session_id','dedup_key','provider_status']:
        op.drop_column('message_deliveries',name)
    op.alter_column('message_deliveries','event_id',nullable=False)
    op.drop_constraint('message_deliveries_status_check','message_deliveries',type_='check')
    op.create_check_constraint('message_deliveries_status_check','message_deliveries',"status IN ('pending','retry','sent','dead')")
    op.drop_constraint('uq_whatsapp_chat_session_tenant_id','whatsapp_chat_sessions',type_='unique')

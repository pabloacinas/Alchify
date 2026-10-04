-- Reduced, disposable PGlite fixture for the contracts owned by Alembic.
-- Never run this file against DATABASE_URL or a production database.
CREATE TABLE restaurantes (id text PRIMARY KEY, name text NOT NULL, timezone text NOT NULL);
CREATE TABLE billing_plans (id text PRIMARY KEY, name text, description text, currency text, active boolean DEFAULT true,updated_at timestamptz DEFAULT now());
CREATE TABLE billing_plan_components (id bigserial PRIMARY KEY,plan_id text REFERENCES billing_plans(id),code text,name text,description text,
  fixed_fee numeric(12,2),meter_code text,included_units numeric(14,2),unit_label text,overage_unit_price numeric(12,4),enabled boolean,is_addon boolean,sort_order integer);
CREATE TABLE billing_subscriptions (
  id bigserial PRIMARY KEY,plan_id text REFERENCES billing_plans(id),display_name text,starts_on date,billing_interval_months integer,
  active boolean,payment_provider text DEFAULT 'local',payer_email text,stripe_tax_enabled boolean DEFAULT false,
  agreement_snapshot jsonb,pending_restaurant_ids jsonb DEFAULT '[]',stripe_customer_id text,stripe_subscription_id text UNIQUE,
  payment_status text,checkout_session_id text,checkout_url text,checkout_expires_at timestamptz,checkout_generation integer DEFAULT 0,
  period_start timestamptz,period_end timestamptz,paid_through timestamptz,cancellation_requested_at timestamptz,
  cancellation_effective_at timestamptz,created_at timestamptz DEFAULT now(),updated_at timestamptz DEFAULT now()
);
CREATE TABLE billing_subscription_restaurants (id bigserial PRIMARY KEY,subscription_id bigint REFERENCES billing_subscriptions(id),
  restaurant_id text REFERENCES restaurantes(id),joined_at timestamptz DEFAULT now(),left_at timestamptz,cancellation_requested_at timestamptz,cancellation_effective_at timestamptz,
  CHECK(left_at IS NULL OR left_at>=joined_at));
CREATE UNIQUE INDEX uq_billing_current_membership_restaurant ON billing_subscription_restaurants(restaurant_id) WHERE left_at IS NULL;
CREATE TABLE billing_usage_events(id bigserial PRIMARY KEY,subscription_id bigint REFERENCES billing_subscriptions(id),restaurant_id text,
  meter_code text,quantity numeric(14,2),occurred_at timestamptz,source text,reference text,details jsonb DEFAULT '{}',updated_at timestamptz DEFAULT now());
CREATE TABLE billing_payment_operations (id uuid PRIMARY KEY,subscription_id bigint REFERENCES billing_subscriptions(id) ON DELETE RESTRICT,
  kind text,payload jsonb DEFAULT '{}',status text DEFAULT 'pending',error text,created_at timestamptz DEFAULT now(),updated_at timestamptz DEFAULT now());
CREATE TABLE billing_cycles (id bigserial PRIMARY KEY,subscription_id bigint REFERENCES billing_subscriptions(id) ON DELETE RESTRICT,
  period_start timestamptz,period_end timestamptz,variable_amount_minor bigint,snapshot jsonb,stripe_invoice_id text,status text DEFAULT 'closed',created_at timestamptz DEFAULT now(),
  UNIQUE(subscription_id,period_start,period_end),CHECK(period_end>period_start));
CREATE TABLE billing_invoices (stripe_invoice_id text PRIMARY KEY,subscription_id bigint REFERENCES billing_subscriptions(id) ON DELETE RESTRICT,
  status text,currency text,total_minor bigint,paid_minor bigint DEFAULT 0,hosted_url text,pdf_url text,created_at timestamptz,updated_at timestamptz DEFAULT now());
CREATE TABLE billing_stripe_events (id text PRIMARY KEY,event_type text,object_id text,status text DEFAULT 'pending',error text,created_at timestamptz DEFAULT now(),processed_at timestamptz);
CREATE TABLE admin_audit_log(id bigserial PRIMARY KEY,admin_user_id bigint,username_snapshot text,action text,entity_type text,entity_id text,
  before_snapshot jsonb,after_snapshot jsonb,metadata jsonb,created_at timestamptz DEFAULT now());

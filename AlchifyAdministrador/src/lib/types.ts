export type Json = string | number | boolean | null | { [key: string]: Json } | Json[];

export type Component = {
  id?: number;
  code: string;
  name: string;
  description: string;
  fixed_fee: number;
  meter_code: string;
  included_units: number;
  unit_label: string;
  overage_unit_price: number;
  is_addon: boolean;
  enabled: boolean;
  sort_order: number;
};

export type PlanSummary = {
  id: string;
  name: string;
  description: string | null;
  currency: string;
  active: boolean;
  subscription_count: number;
  restaurant_count: number;
  monthly_fixed: number;
  updated_at: string;
};

export type PlanDetail = PlanSummary & {
  components: Component[];
  subscriptions: Subscription[];
};

export type Restaurant = {
  id: string;
  name: string;
  timezone: string;
};

export type Subscription = {
  id: number;
  plan_id: string;
  display_name: string | null;
  starts_on: string;
  billing_interval_months: number;
  active: boolean;
  updated_at: string;
  members: Restaurant[];
  payment_provider?: string;
  cancellation_effective_at?: string | null;
};

export type UsageEvent = {
  id: number;
  subscription_id: number;
  restaurant_id: string;
  restaurant_name: string;
  meter_code: string;
  quantity: number;
  occurred_at: string;
  source: string;
  reference: string | null;
  details: Record<string, Json>;
  updated_at: string;
};

export type ConsumptionPreview = {
  period_timezone: string;
  subscription: Subscription;
  plan_name: string;
  currency: string;
  cycle_start: string;
  cycle_end: string;
  estimate: {
    fixedMonthly: number;
    fixedAmount: number;
    variableAmount: number;
    currentTotal: number;
    meters: Array<{ code: string; name: string; unitLabel: string; included: number; used: number; remaining: number; overage: number; overageUnitPrice: number; variable: number }>;
  };
};

export type AuditEntry = {
  id: number;
  batch_id: string | null;
  username_snapshot: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  restaurant_id: string | null;
  before_snapshot: Json;
  after_snapshot: Json;
  metadata: Record<string, Json>;
  created_at: string;
};

export type DashboardData = {
  restaurants: Array<Restaurant & {
    subscription_id: number | null;
    plan_id: string | null;
    plan_name: string | null;
    fixed_monthly: number;
    used_units: number;
    next_charge_on: string | null;
  }>;
  plans: PlanSummary[];
  totals: { restaurants: number; activePlans: number; monthlyFixed: number; usageEvents: number };
};

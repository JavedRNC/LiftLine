// Shapes returned by the LiftLine API (see docs/api.md). Money is always in paise.

export type Role = 'super_admin' | 'owner' | 'manager' | 'trainer' | 'front_desk' | 'member';

export interface Me {
  id: number;
  gym_id: number | null;
  login_id: string;
  name: string;
  role: Role;
  must_change_password: boolean;
  permissions: string[];
  member_id: number | null;
}

export interface TokenOut {
  access_token: string;
  must_change_password: boolean;
  role: Role;
}

export interface Gym {
  code: string;
  name: string;
  phone: string | null;
  logo_url: string | null;
  timezone: string;
  modules: string[];
}

export interface Plan {
  id: number;
  name: string;
  duration_days: number;
  price_paise: number;
  joining_fee_paise: number;
  max_freeze_days: number;
  active: boolean;
}

export type MembershipStatus = 'pending_payment' | 'active' | 'expired' | 'frozen' | 'cancelled';

export interface Membership {
  id: number;
  member_id: number;
  membership_plan_id: number;
  start_date: string;
  end_date: string;
  status: MembershipStatus;
  amount_due_paise: number;
  discount_paise: number;
  paid_paise: number;
  balance_paise: number;
  freeze_days_used: number;
  frozen_from: string | null;
  frozen_until: string | null;
  note?: string | null;
}

export interface Member {
  id: number;
  member_no?: number | null;
  name: string;
  phone: string;
  email: string | null;
  gender: string | null;
  photo_url: string | null;
  join_date: string;
  active: boolean;
  user_id: number | null;
}

export interface MemberDetail extends Member {
  health_notes: string | null;
  current_membership: Membership | null;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface MemberCreated {
  member: Member;
  login_id: string | null;
  temp_password: string | null;
}

export interface Payment {
  id: number;
  member_id: number;
  membership_id: number | null;
  amount_paise: number;
  method: string;
  status: string;
  invoice_no: string | null;
  paid_at: string | null;
  note?: string | null;
  pt_subscription_id?: number | null;
}

export interface CheckIn {
  id: number;
  member_id: number;
  at: string;
  day: string;
  method: string;
}

export interface Dashboard {
  active_members: number;
  todays_checkins: number;
  revenue_today_paise: number;
  revenue_month_paise: number;
  new_members_month: number;
  expiring_7_days: number;
  dues_paise: number;
  members_with_dues: number;
  pending_reminders: number;
  upi_to_confirm: number;
}

export interface Reminder {
  id: number;
  member_id: number | null;
  member_name: string | null;
  phone: string | null;
  kind: string;
  channel: string;
  status: string;
  day: string;
  message: string;
  whatsapp_url: string | null;
}

export interface ClassItem {
  id: number;
  title: string;
  trainer_id: number | null;
  trainer_name: string | null;
  starts_at: string;
  ends_at: string;
  capacity: number;
  room: string | null;
  cancelled: boolean;
  booked: number;
  waitlist: number;
  my_status: string | null;
}

export interface Booking {
  id: number;
  class_session_id: number;
  member_id: number;
  member_name: string | null;
  status: string;
}

export interface WorkoutItem {
  id?: number;
  day: string;
  exercise: string;
  sets: number | null;
  reps: string | null;
  weight: string | null;
  rest_seconds?: number | null;
  notes: string | null;
}

export interface WorkoutPlan {
  id: number;
  member_id: number;
  title: string;
  notes: string | null;
  items: WorkoutItem[];
}

export interface DietPlan {
  id: number;
  title: string;
  meals: { time: string; name: string; items: string }[];
  notes: string | null;
}

export interface Measurement {
  id: number;
  measured_on: string;
  weight_kg: number | null;
  height_cm: number | null;
  body_fat_pct: number | null;
  waist_cm: number | null;
  bmi: number | null;
}

export interface PayLink {
  url: string;
  expires_at: string;
}

export interface MembershipFull extends Membership {
  note: string | null;
}

export interface Due {
  membership: Membership;
  member_name: string;
  member_phone: string;
  plan_name: string;
}

export interface Staff {
  id: number;
  login_id: string;
  name: string;
  role: Role;
  permissions: string[];
  active: boolean;
}

export interface GymSettings {
  code: string;
  name: string;
  phone: string | null;
  address: string | null;
  logo_url: string | null;
  timezone: string;
  currency: string;
  gstin: string | null;
  gst_rate_bp: number;
  branding: { primary_color?: string; accent_color?: string; theme?: string | null };
  settings: Record<string, unknown>;
  razorpay_key_id: string | null;
  razorpay_configured: boolean;
  razorpay_webhook_configured: boolean;
  online_payments: boolean;
  upi_id: string | null;
  upi_payments: boolean;
  saas_plan: string | null;
  modules: string[];
}

export interface Lead {
  id: number;
  name: string;
  phone: string;
  source: string | null;
  interest: string | null;
  status: "new" | "trial" | "converted" | "lost";
  follow_up_on: string | null;
  notes: string | null;
  member_id: number | null;
  created_at: string;
}

export interface StaffAttendance {
  id: number;
  user_id: number;
  day: string;
  check_in: string | null;
  check_out: string | null;
  status: string;
}

export interface PayrollRow {
  id: number;
  user_id: number;
  month: string;
  working_days: number;
  present_days: number;
  leave_days: number;
  gross_paise: number;
  deductions_paise: number;
  bonus_paise: number;
  net_paise: number;
  status: "draft" | "paid";
}

export interface AuditRow {
  id: number;
  actor_name: string | null;
  action: string;
  entity: string;
  entity_id: number | null;
  summary: Record<string, unknown>;
  ip: string | null;
  at: string;
}

export interface AdminGym {
  id: number;
  code: string;
  name: string;
  phone: string | null;
  timezone: string;
  suspended: boolean;
  saas_plan_id: number | null;
  saas_plan_code: string | null;
}

export interface UpiRequest {
  uri: string;
  upi_id: string;
  payee_name: string;
  amount_paise: number;
  membership_id: number;
}

export interface UpiPending {
  payment: Payment;
  member_name: string;
  member_phone: string;
  plan_name: string | null;
  created_at: string;
}

export interface Card {
  gym_name: string;
  gym_code: string;
  gym_phone: string | null;
  logo_url: string | null;
  branding: { primary_color?: string; accent_color?: string };
  member_id: number;
  member_no: string;
  name: string;
  phone: string;
  photo_url: string | null;
  plan_name: string | null;
  status: string;
  valid_till: string | null;
  qr: string;
  qr_kind: "daily" | "card";
  qr_valid_on: string | null;
}

export interface Stats {
  total_visits: number;
  visits_this_month: number;
  current_streak: number;
  longest_streak: number;
  last_visit: string | null;
  badges: { key: string; title: string; earned_on: string | null }[];
  next_badge: { title: string; progress: number; target: number } | null;
}

export interface Referral {
  code: string | null;
  reward_days: number;
  joined: number;
  rewarded: number;
  days_earned: number;
  credit_days: number;
  referred: { id: number; name: string; rewarded: boolean }[];
  share_message: string;
  referred_by?: { id: number; name: string } | null;
}

export interface PTPackage {
  id: number;
  name: string;
  sessions: number;
  validity_days: number;
  price_paise: number;
  active: boolean;
}

export interface PTSub {
  id: number;
  member_id: number;
  member_name: string | null;
  package_name: string | null;
  trainer_id: number | null;
  trainer_name: string | null;
  sessions_total: number;
  sessions_used: number;
  sessions_left: number;
  start_date: string;
  end_date: string;
  amount_due_paise: number;
  paid_paise: number;
  balance_paise: number;
  status: string;
}

export interface PTSessionRow {
  id: number;
  at: string;
  day: string;
  notes: string | null;
}

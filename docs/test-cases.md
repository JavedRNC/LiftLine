# Test cases

Generated from `backend/tests` by `tools/gen_test_cases.py`. Do not edit by hand.

## Access Matrix

Access matrix: each role can call exactly the endpoints it should.

- `test_access_matrix`
- `test_extra_permission_grant_works_and_unknown_is_rejected`
- `test_staff_cannot_create_owner_or_super_admin`

## Auth

- `test_login_ok_returns_token`
- `test_bad_password_and_unknown_user_look_identical`
- `test_same_login_id_in_other_gym_does_not_match`
- `test_me_requires_token`
- `test_must_change_password_gate_and_stamp_invalidation`
- `test_password_change_requires_current`
- `test_alg_none_and_wrong_key_rejected`
- `test_expired_token_rejected`
- `test_account_ip_limit_blocks_even_correct_password`
- `test_spoofed_forwarded_headers_do_not_bypass_ip_limit`
- `test_db_lockout_after_repeated_failures`
- `test_suspended_gym_blocks_login_and_tokens`
- `test_prod_refuses_unsafe_secret`
- `test_locked_real_account_and_fake_account_look_the_same`: No account enumeration through the lockout: both get 429 after the same number of tries.
- `test_forwarded_for_ignored_unless_trusted`
- `test_prod_refuses_demo_seed`

## Billing

Phase 2: part payments, discounts, freeze/cancel, refunds, invoices, Razorpay, pay links.

- `test_part_payment_activates_and_tracks_dues`
- `test_activate_only_when_fully_paid_setting`
- `test_discount_needs_permission_and_full_discount_is_complimentary`
- `test_freeze_blocks_checkin_extends_end_and_unfreeze_returns_days`
- `test_front_desk_cannot_freeze_or_cancel`
- `test_refund_owner_only_and_reduces_paid`
- `test_gst_math_and_amount_in_words`
- `test_invoice_staff_and_own_member_only`
- `test_member_pays_online_from_app`
- `test_member_cannot_pay_for_someone_else`
- `test_webhook_signature_and_idempotency`
- `test_webhook_amount_mismatch_not_settled`
- `test_online_payment_without_keys_is_400`
- `test_pay_link_page_and_payment`
- `test_renew_link_creates_membership_on_first_use`
- `test_link_tokens_and_login_tokens_do_not_mix`
- `test_settings_validation_and_permissions`
- `test_member_self_service_links_offline_then_online`

## Classes Programs

Phase 3: classes & bookings, trainer assignments, workout/diet plans, measurements.

- `test_capacity_waitlist_and_promotion`
- `test_booking_rules`
- `test_weekly_repeat_and_validation`
- `test_trainer_marks_attendance_for_own_class_only`
- `test_classes_need_pro_plan`
- `test_trainer_programs_only_for_assigned_members`
- `test_reassigning_trainer_ends_old_assignment`
- `test_measurements_and_bmi`

## Engage

ID cards, streaks/badges, referrals, PT packages — including the ways they could be abused.

- `test_card_numbers_are_per_gym_and_sequential`
- `test_member_card_and_daily_qr_checkin`
- `test_stale_or_forged_app_qr_is_rejected`
- `test_printed_card_checkin_and_reissue`
- `test_card_endpoints_permissions`
- `test_expired_member_card_says_expired`
- `test_streak_math_with_weekly_off`
- `test_member_stats_endpoint`
- `test_referral_reward_only_after_referred_pays`
- `test_referral_credit_when_referrer_has_no_plan`
- `test_referral_abuse_cases`
- `test_pt_sell_pay_and_trainer_marks_sessions`
- `test_pt_completion_undo_and_expiry`
- `test_pt_abuse_cases`
- `test_pt_trainer_lists_only_own`

## Flows

End-to-end workflow: join -> pay -> check in -> dashboard, plus the business rules.

- `test_join_pay_checkin_dashboard`
- `test_renewal_starts_after_current_and_skips_joining_fee`
- `test_overlapping_and_double_pending_rejected`
- `test_checkin_requires_paid_membership`
- `test_overpayment_rejected_and_fully_paid_cannot_pay_again`
- `test_duplicate_phone_rejected`
- `test_soft_delete_keeps_history_and_disables_login`
- `test_member_search_and_pagination`
- `test_member_sees_own_profile_and_checkins`
- `test_money_and_member_changes_are_audited`
- `test_seed_is_idempotent`

## Gate

Request gate: excess concurrent requests get a fast 503 instead of deadlocking the pool.

- `test_gate_sheds_load_and_recovers`

## Import Reminders

Excel import + reminders + the daily job.

- `test_template_download`
- `test_dry_run_reports_every_error`
- `test_import_creates_members_memberships_and_logins`
- `test_import_permissions_and_bad_files`
- `test_without_online_payments_reminders_say_pay_at_desk`
- `test_expiring_member_gets_one_reminder_with_renew_link`
- `test_renewed_member_is_not_reminded`
- `test_custom_template_and_birthday`
- `test_daily_job_needs_token_and_expires_memberships`
- `test_reminders_disabled_setting`
- `test_trainer_cannot_see_reminders`

## Ops

Phase 4/5: leads, staff attendance & payroll, audit, reports, media signing.

- `test_lead_lifecycle_and_conversion`
- `test_payroll_math`
- `test_staff_self_attendance_and_payroll_flow`
- `test_audit_view_owner_only_and_filters`
- `test_excel_reports`
- `test_media_signing_and_photo_url_validation`

## Review Fixes

Regression tests for the 2 Dec 2026 code/security review, plus direct UPI payments.

- `test_1_exports_never_contain_live_formulas`
- `test_2_staff_cannot_grant_more_than_they_have`
- `test_3_heavy_endpoints_run_in_threadpool`
- `test_4_removed_member_can_rejoin_with_same_phone`
- `test_5_stale_unpaid_membership_is_closed_by_daily_job`
- `test_5_front_desk_can_cancel_only_unpaid_sales`
- `test_6_settings_are_type_checked`
- `test_6_templates_cannot_reach_python_attributes`
- `test_7_phone_change_moves_login_and_rejects_duplicates`
- `test_9_overpayment_is_recorded_and_flagged`
- `test_10_checkin_unique_per_member_per_day`
- `test_12_photo_must_come_from_our_cloudinary_account`
- `test_13_staff_pay_links_refused_without_online_payments`
- `test_13_pay_page_has_strict_csp`
- `test_15_full_refund_makes_membership_unpaid_again`
- `test_15_invoice_number_uses_gym_local_year`
- `test_upi_id_validation`
- `test_upi_request_uri_has_amount_and_payee`
- `test_upi_member_claim_then_staff_confirm`
- `test_upi_reject_and_rules`
- `test_upi_not_set_up`
- `test_upi_mentioned_in_offline_reminders`
- `test_upi_trainer_cannot_confirm`

## Tenancy

Tenant isolation: gym B can never see or touch gym A's data.

- `test_cross_tenant_reads_are_404`
- `test_cross_tenant_writes_are_404`
- `test_gym_id_in_body_is_ignored`
- `test_plans_and_dashboard_are_per_gym`
- `test_same_phone_allowed_in_two_gyms`

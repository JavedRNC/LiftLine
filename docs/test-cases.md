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

## Flows

End-to-end workflow: join -> pay -> check in -> dashboard, plus the business rules.

- `test_join_pay_checkin_dashboard`
- `test_renewal_starts_after_current_and_skips_joining_fee`
- `test_overlapping_and_double_pending_rejected`
- `test_checkin_requires_paid_membership`
- `test_payment_amount_must_match_and_cannot_pay_twice`
- `test_duplicate_phone_rejected`
- `test_soft_delete_keeps_history_and_disables_login`
- `test_member_search_and_pagination`
- `test_member_sees_own_profile_and_checkins`
- `test_money_and_member_changes_are_audited`
- `test_seed_is_idempotent`

## Gate

Request gate: excess concurrent requests get a fast 503 instead of deadlocking the pool.

- `test_gate_sheds_load_and_recovers`

## Tenancy

Tenant isolation: gym B can never see or touch gym A's data.

- `test_cross_tenant_reads_are_404`
- `test_cross_tenant_writes_are_404`
- `test_gym_id_in_body_is_ignored`
- `test_plans_and_dashboard_are_per_gym`
- `test_same_phone_allowed_in_two_gyms`

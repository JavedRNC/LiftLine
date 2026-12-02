"use client";
import Link from "next/link";

import { Alert, Loading, PageTitle, Stat, useLoad } from "@/components/ui";
import { api } from "@/lib/api";
import { rupees } from "@/lib/format";
import type { Dashboard } from "@/lib/types";

export default function DashboardPage() {
  const { data, error } = useLoad(() => api.get<Dashboard>("/dashboard"));
  return (
    <>
      <PageTitle title="Dashboard" />
      <Alert error={error} />
      {!data ? (
        error ? null : <Loading />
      ) : (
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <Stat label="Active members" value={data.active_members} />
          <Stat label="Today's check-ins" value={data.todays_checkins} />
          <Stat label="Revenue today" value={rupees(data.revenue_today_paise)} />
          <Stat label="Revenue this month" value={rupees(data.revenue_month_paise)} />
          <Stat label="New members this month" value={data.new_members_month} />
          <Stat label="Expiring in 7 days" value={data.expiring_7_days} tone={data.expiring_7_days ? "warn" : undefined} />
          <Link href="/payments/">
            <Stat label={`Dues (${data.members_with_dues} members)`} value={rupees(data.dues_paise)} tone={data.dues_paise ? "warn" : undefined} />
          </Link>
          {data.upi_to_confirm ? (
            <Link href="/payments/?tab=upi">
              <Stat label="UPI payments to confirm" value={data.upi_to_confirm} tone="warn" />
            </Link>
          ) : null}
          <Link href="/reminders/">
            <Stat label="Reminders to send" value={data.pending_reminders} tone={data.pending_reminders ? "warn" : undefined} />
          </Link>
        </div>
      )}
    </>
  );
}

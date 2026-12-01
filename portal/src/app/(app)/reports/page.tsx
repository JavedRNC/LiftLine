"use client";
import { useState } from "react";

import { Alert, Button, Card, Input, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";

export default function ReportsPage() {
  const today = new Date().toISOString().slice(0, 10);
  const [from, setFrom] = useState(today.slice(0, 8) + "01");
  const [to, setTo] = useState(today);
  const [error, setError] = useState<string | null>(null);
  const dl = async (path: string, name: string) => {
    setError(null);
    try {
      await api.download(path, name);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Download failed");
    }
  };
  return (
    <>
      <PageTitle title="Reports" />
      <Alert error={error} />
      <Card title="Snapshot (today)">
        <div className="flex flex-wrap gap-2">
          <Button kind="secondary" onClick={() => dl("/reports/members.xlsx", "members.xlsx")}>Members & expiry</Button>
          <Button kind="secondary" onClick={() => dl("/reports/dues.xlsx", "dues.xlsx")}>Dues</Button>
          <Button kind="secondary" onClick={() => dl("/reports/leads.xlsx", "leads.xlsx")}>Enquiries</Button>
        </div>
      </Card>
      <Card title="For a period">
        <div className="mb-3 flex flex-wrap gap-3">
          <Input label="From" type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
          <Input label="To" type="date" value={to} onChange={(e) => setTo(e.target.value)} />
        </div>
        <div className="flex flex-wrap gap-2">
          <Button kind="secondary" onClick={() => dl(`/reports/payments.xlsx?from=${from}&to=${to}`, "payments.xlsx")}>Payments / revenue</Button>
          <Button kind="secondary" onClick={() => dl(`/reports/checkins.xlsx?from=${from}&to=${to}`, "checkins.xlsx")}>Check-ins</Button>
        </div>
      </Card>
    </>
  );
}

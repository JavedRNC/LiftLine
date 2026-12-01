"use client";
import { useState } from "react";

import { Alert, Button, Loading, PageTitle, Select, Table, Td, useLoad } from "@/components/ui";
import { api } from "@/lib/api";
import { niceDateTime } from "@/lib/format";
import type { AuditRow } from "@/lib/types";

export default function AuditPage() {
  const [action, setAction] = useState("");
  const [before, setBefore] = useState<number | null>(null);
  const { data, error } = useLoad(
    () => api.get<AuditRow[]>(`/audit?limit=100${action ? `&action=${action}` : ""}${before ? `&before_id=${before}` : ""}`),
    [action, before],
  );
  return (
    <>
      <PageTitle title="Activity log">
        <Select value={action} onChange={(e) => { setBefore(null); setAction(e.target.value); }}>
          <option value="">Everything</option>
          <option value="payment">Payments</option>
          <option value="membership">Memberships</option>
          <option value="member">Members</option>
          <option value="staff">Staff</option>
          <option value="payroll">Payroll</option>
          <option value="gym">Settings</option>
          <option value="auth">Logins</option>
        </Select>
      </PageTitle>
      <Alert error={error} />
      {!data ? (
        <Loading />
      ) : (
        <>
          <Table head={["When", "Who", "Action", "Details", "IP"]} empty={data.length === 0}>
            {data.map((a) => (
              <tr key={a.id}>
                <Td className="whitespace-nowrap">{niceDateTime(a.at)}</Td>
                <Td>{a.actor_name ?? "system"}</Td>
                <Td className="font-mono text-xs">{a.action}</Td>
                <Td className="max-w-md break-all font-mono text-xs text-gray-600">{JSON.stringify(a.summary)}</Td>
                <Td className="text-xs">{a.ip ?? ""}</Td>
              </tr>
            ))}
          </Table>
          {data.length === 100 ? (
            <Button className="mt-3" kind="secondary" onClick={() => setBefore(data[data.length - 1].id)}>Older →</Button>
          ) : null}
        </>
      )}
    </>
  );
}

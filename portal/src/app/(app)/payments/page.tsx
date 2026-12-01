"use client";
import Link from "next/link";
import { useState } from "react";

import { Alert, Badge, Button, Loading, PageTitle, Table, Td, useLoad } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { niceDate, rupees } from "@/lib/format";
import type { Due, Payment } from "@/lib/types";

export default function PaymentsPage() {
  const { can } = useAuth();
  const [tab, setTab] = useState<"dues" | "recent">("dues");
  const dues = useLoad(() => api.get<Due[]>("/dues"));
  const recent = useLoad(() => (can("payments:view") ? api.get<Payment[]>("/payments?limit=200") : Promise.resolve<Payment[]>([])), [can("payments:view")]);
  const totalDue = dues.data?.reduce((a, d) => a + d.membership.balance_paise, 0) ?? 0;

  return (
    <>
      <PageTitle title="Payments & dues">
        <Button kind={tab === "dues" ? "primary" : "secondary"} onClick={() => setTab("dues")}>Dues</Button>
        {can("payments:view") ? (
          <Button kind={tab === "recent" ? "primary" : "secondary"} onClick={() => setTab("recent")}>Recent payments</Button>
        ) : null}
      </PageTitle>
      {tab === "dues" ? (
        <>
          <Alert error={dues.error} />
          {!dues.data ? (
            <Loading />
          ) : (
            <>
              <p className="mb-3 text-gray-600">
                {dues.data.length} memberships owe <b>{rupees(totalDue)}</b>
              </p>
              <Table head={["Member", "Phone", "Plan", "Period", "Status", "Paid", "Balance"]} empty={dues.data.length === 0}>
                {dues.data.map((d) => (
                  <tr key={d.membership.id}>
                    <Td>
                      <Link className="font-semibold text-brand hover:underline" href={`/members/view/?id=${d.membership.member_id}`}>
                        {d.member_name}
                      </Link>
                    </Td>
                    <Td>{d.member_phone}</Td>
                    <Td>{d.plan_name}</Td>
                    <Td>
                      {niceDate(d.membership.start_date)} – {niceDate(d.membership.end_date)}
                    </Td>
                    <Td>
                      <Badge status={d.membership.status} />
                    </Td>
                    <Td>{rupees(d.membership.paid_paise)}</Td>
                    <Td className="font-bold text-amber-700">{rupees(d.membership.balance_paise)}</Td>
                  </tr>
                ))}
              </Table>
            </>
          )}
        </>
      ) : (
        <>
          <Alert error={recent.error} />
          {!recent.data ? (
            <Loading />
          ) : (
            <Table head={["Date", "Receipt", "Member", "Method", "Amount", "Status", ""]} empty={recent.data.length === 0}>
              {recent.data.map((p) => (
                <tr key={p.id}>
                  <Td>{niceDate(p.paid_at)}</Td>
                  <Td>{p.invoice_no ?? "-"}</Td>
                  <Td>
                    <Link className="text-brand hover:underline" href={`/members/view/?id=${p.member_id}`}>
                      #{p.member_id}
                    </Link>
                  </Td>
                  <Td>{p.method.toUpperCase()}</Td>
                  <Td>{rupees(p.amount_paise)}</Td>
                  <Td>
                    <Badge status={p.status} />
                  </Td>
                  <Td>{p.invoice_no ? <Button small kind="secondary" onClick={() => api.openHtml(`/payments/${p.id}/invoice`)}>Receipt</Button> : null}</Td>
                </tr>
              ))}
            </Table>
          )}
        </>
      )}
    </>
  );
}

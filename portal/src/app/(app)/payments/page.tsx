"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { Alert, Badge, Button, Loading, PageTitle, Table, Td, useAction, useLoad } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { niceDate, niceDateTime, rupees } from "@/lib/format";
import type { Due, Payment, UpiPending } from "@/lib/types";

type Tab = "dues" | "upi" | "recent";

export default function PaymentsPage() {
  return (
    <Suspense fallback={<Loading />}>
      <Payments />
    </Suspense>
  );
}

function Payments() {
  const { can, gym } = useAuth();
  const initial = useSearchParams().get("tab");
  const [tab, setTab] = useState<Tab>(initial === "upi" || initial === "recent" ? initial : "dues");
  const canView = can("payments:view");
  const dues = useLoad(() => api.get<Due[]>("/dues"));
  const upi = useLoad(() => api.get<UpiPending[]>("/payments/upi-pending"));
  const recent = useLoad(() => (canView ? api.get<Payment[]>("/payments?limit=200") : Promise.resolve<Payment[]>([])), [canView]);
  const act = useAction();
  const totalDue = dues.data?.reduce((a, d) => a + d.membership.balance_paise, 0) ?? 0;

  const refreshAll = async () => {
    await Promise.all([upi.reload(), dues.reload(), recent.reload()]);
  };

  return (
    <>
      <PageTitle title="Payments & dues">
        <Button kind={tab === "dues" ? "primary" : "secondary"} onClick={() => setTab("dues")}>Dues</Button>
        {gym?.upi_payments || upi.data?.length ? (
          <Button kind={tab === "upi" ? "primary" : "secondary"} onClick={() => setTab("upi")}>
            UPI to confirm{upi.data?.length ? ` (${upi.data.length})` : ""}
          </Button>
        ) : null}
        {canView ? (
          <Button kind={tab === "recent" ? "primary" : "secondary"} onClick={() => setTab("recent")}>Recent payments</Button>
        ) : null}
      </PageTitle>
      <Alert error={act.error} ok={act.ok} />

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
      ) : tab === "upi" ? (
        <>
          <p className="mb-3 text-gray-600">
            Members who paid by UPI from the app. Check your bank / UPI app for the money{gym?.upi_id ? ` (to ${gym.upi_id})` : ""}, then confirm.
            Nothing is activated until you confirm.
          </p>
          <Alert error={upi.error} />
          {!upi.data ? (
            <Loading />
          ) : (
            <Table head={["When", "Member", "Plan", "Amount", "Reference", ""]} empty={upi.data.length === 0}>
              {upi.data.map((u) => (
                <tr key={u.payment.id}>
                  <Td className="whitespace-nowrap">{niceDateTime(u.created_at)}</Td>
                  <Td>
                    <Link className="font-semibold text-brand hover:underline" href={`/members/view/?id=${u.payment.member_id}`}>
                      {u.member_name}
                    </Link>
                    <div className="text-xs text-gray-500">{u.member_phone}</div>
                  </Td>
                  <Td>{u.plan_name ?? "-"}</Td>
                  <Td className="font-bold">{rupees(u.payment.amount_paise)}</Td>
                  <Td className="text-xs text-gray-600">{u.payment.note}</Td>
                  <Td className="space-x-1 whitespace-nowrap">
                    <Button small kind="ok" onClick={() => act.run(async () => { await api.post(`/payments/${u.payment.id}/confirm`); await refreshAll(); }, "Payment confirmed")}>
                      Received
                    </Button>
                    <Button
                      small
                      kind="danger"
                      onClick={() => {
                        const reason = prompt("Why reject? (e.g. not received)");
                        if (reason && reason.length >= 2)
                          return act.run(async () => { await api.post(`/payments/${u.payment.id}/reject`, { reason }); await refreshAll(); }, "Rejected");
                      }}>
                      Not received
                    </Button>
                  </Td>
                </tr>
              ))}
            </Table>
          )}
        </>
      ) : (
        <>
          <Alert error={recent.error} />
          {!recent.data ? (
            <Loading />
          ) : (
            <Table head={["Date", "Receipt", "Member", "Method", "Amount", "Status", "Note", ""]} empty={recent.data.length === 0}>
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
                  <Td className={p.note?.includes("OVERPAID") ? "text-xs font-bold text-red-700" : "text-xs text-gray-500"}>{p.note ?? ""}</Td>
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

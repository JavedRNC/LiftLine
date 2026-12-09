"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { ResetResult, TempPasswordCard } from "@/components/temp-password";
import { UpiQr } from "@/components/upi-qr";
import { Alert, Badge, Button, Card, Input, Loading, PageTitle, Select, Table, Td, useAction, useLoad } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { daysLeft, niceDate, rupees, toPaise } from "@/lib/format";
import type { Card as CardData, MemberDetail, Membership, PayLink, Payment, Plan, PTPackage, PTSub, Referral, Staff, Stats } from "@/lib/types";
import { IdCard } from "@/components/id-card";

export default function MemberViewPage() {
  return (
    <Suspense fallback={<Loading />}>
      <MemberView />
    </Suspense>
  );
}

function MemberView() {
  const id = useSearchParams().get("id") ?? "";
  const { can, hasModule, me, gym } = useAuth();
  const router = useRouter();
  const act = useAction();
  const [reset, setReset] = useState<ResetResult | null>(null);
  const { data, error, reload } = useLoad(async () => {
    const [m, history, plans, payments, staff] = await Promise.all([
      api.get<MemberDetail>(`/members/${id}`),
      api.get<Membership[]>(`/members/${id}/memberships`),
      api.get<Plan[]>("/plans"),
      can("payments:view") ? api.get<Payment[]>(`/payments?member_id=${id}`) : Promise.resolve<Payment[]>([]),
      can("staff:manage") ? api.get<Staff[]>("/staff") : Promise.resolve<Staff[]>([]),
    ]);
    const [stats, referral, ptSubs, ptPkgs] = await Promise.all([
      api.get<Stats>(`/members/${id}/stats`),
      api.get<Referral>(`/members/${id}/referral`),
      api.get<PTSub[]>(`/pt/subscriptions?member_id=${id}`),
      api.get<PTPackage[]>("/pt/packages"),
    ]);
    return { m, history, plans, payments, stats, referral, ptSubs, ptPkgs, trainers: staff.filter((s) => s.role === "trainer" && s.active) };
  }, [id]);

  const run = async (fn: () => Promise<unknown>, msg: string) => {
    if (await act.run(fn, msg)) await reload();
  };

  if (!id) return <Alert error="No member selected" />;
  if (!data) return error ? <Alert error={error} /> : <Loading />;
  const { m, history, plans, payments, stats, referral, ptSubs, ptPkgs, trainers } = data;
  const cur = m.current_membership;
  const owing = history.find((h) => h.balance_paise > 0 && ["pending_payment", "active", "frozen"].includes(h.status));
  const planName = (pid: number) => plans.find((p) => p.id === pid)?.name ?? "Plan";

  return (
    <>
      <PageTitle title={m.name}>
        {cur?.status === "active" && can("checkins:mark") ? (
          <Button kind="ok" onClick={() => run(() => api.post("/checkins", { member_id: m.id, method: "manual" }), "Checked in")}>Check in</Button>
        ) : null}
        {can("staff:manage") && m.active ? (
          <Button
            kind="secondary"
            onClick={() => {
              if (!confirm(`Reset ${m.name}'s app password? They'll be signed out and get a temporary password.`)) return;
              return act.run(async () => setReset(await api.post<ResetResult>(`/members/${m.id}/reset-password`, {})));
            }}>
            Reset password
          </Button>
        ) : null}
        {can("members:delete") && m.active ? (
          <Button
            kind="danger"
            onClick={() => {
              if (!confirm(`Remove ${m.name}? Their history is kept and their app login is disabled.`)) return;
              return act.run(async () => {
                await api.del(`/members/${m.id}`);
                router.push("/members/");
              });
            }}>
            Remove
          </Button>
        ) : null}
      </PageTitle>
      <Alert error={act.error} ok={act.ok} />
      {reset ? <TempPasswordCard result={reset} gymCode={gym?.code} phone={m.phone} onClose={() => setReset(null)} /> : null}
      <p className="-mt-4 mb-4 text-sm text-gray-600">
        Member no. <b>{m.member_no ?? "-"}</b> · {stats.total_visits} visits · {stats.visits_this_month} this month ·
        🔥 {stats.current_streak}-day streak (best {stats.longest_streak})
        {referral.code ? <> · referral code <b className="font-mono">{referral.code}</b> ({referral.joined} joined, {referral.days_earned} days earned)</> : null}
        {referral.referred_by ? <> · referred by <Link className="text-brand" href={`/members/view/?id=${referral.referred_by.id}`}>{referral.referred_by.name}</Link></> : null}
      </p>
      <div className="grid gap-4 md:grid-cols-2">
        <Profile m={m} onSaved={reload} canEdit={can("members:edit")} />
        <div>
          <Card title="Current membership">
            {cur ? (
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="text-lg font-bold">{planName(cur.membership_plan_id)}</span> <Badge status={cur.status} />
                </div>
                <p className="text-sm text-gray-600">
                  {niceDate(cur.start_date)} – {niceDate(cur.end_date)} · <b>{daysLeft(cur.end_date)} days left</b>
                </p>
                {cur.frozen_from ? (
                  <p className="text-sm text-blue-700">
                    Frozen {niceDate(cur.frozen_from)} – {niceDate(cur.frozen_until)}
                  </p>
                ) : null}
                {can("memberships:manage") ? <Lifecycle ms={cur} run={run} /> : null}
              </div>
            ) : (
              <p className="text-gray-500">No active membership</p>
            )}
          </Card>
          {owing && can("payments:take") ? <TakePayment ms={owing} planName={planName(owing.membership_plan_id)} run={run} /> : null}
          {!owing && can("memberships:sell") ? (
            <Sell memberId={m.id} plans={plans} canDiscount={can("memberships:manage")} run={run} />
          ) : null}
          {hasModule("programs") && can("members:edit") && trainers.length ? (
            <AssignTrainer memberId={m.id} trainers={trainers} run={run} />
          ) : null}
        </div>
      </div>

      <PTSection memberId={m.id} subs={ptSubs} pkgs={ptPkgs} trainers={trainers} run={run} />
      {can("members:edit") ? <CardSection memberId={m.id} run={run} /> : null}

      <h2 className="mb-2 mt-6 text-lg font-bold">Membership history</h2>
      <Table head={["Plan", "Period", "Status", "Due", "Paid", "Balance", "Note"]} empty={history.length === 0}>
        {history.map((h) => (
          <tr key={h.id}>
            <Td>{planName(h.membership_plan_id)}</Td>
            <Td>
              {niceDate(h.start_date)} – {niceDate(h.end_date)}
            </Td>
            <Td>
              <Badge status={h.status} />
            </Td>
            <Td>
              {rupees(h.amount_due_paise)}
              {h.discount_paise ? <span className="text-xs text-gray-500"> (−{rupees(h.discount_paise)})</span> : null}
            </Td>
            <Td>{rupees(h.paid_paise)}</Td>
            <Td className={h.balance_paise ? "font-bold text-amber-700" : ""}>{rupees(h.balance_paise)}</Td>
            <Td className="text-xs text-gray-500">{h.note ?? ""}</Td>
          </tr>
        ))}
      </Table>

      {can("payments:view") ? (
        <>
          <h2 className="mb-2 mt-6 text-lg font-bold">Payments</h2>
          <Table head={["Date", "Receipt", "Method", "Amount", "Status", "Note", ""]} empty={payments.length === 0}>
            {payments.map((p) => (
              <tr key={p.id}>
                <Td>{niceDate(p.paid_at)}</Td>
                <Td>{p.invoice_no ?? "-"}</Td>
                <Td>{p.method.toUpperCase()}</Td>
                <Td>{rupees(p.amount_paise)}</Td>
                <Td>
                  <Badge status={p.status} />
                </Td>
                <Td className={p.note?.includes("OVERPAID") ? "text-xs font-bold text-red-700" : "text-xs text-gray-500"}>{p.note ?? ""}</Td>
                <Td className="space-x-2 whitespace-nowrap">
                  {p.invoice_no ? <Button small kind="secondary" onClick={() => api.openHtml(`/payments/${p.id}/invoice`)}>Receipt</Button> : null}
                  {p.status === "paid" && can("payments:refund") ? (
                    <Button
                      small
                      kind="danger"
                      onClick={() => {
                        const reason = prompt("Reason for refund?");
                        if (reason) return run(() => api.post(`/payments/${p.id}/refund`, { reason }), "Refunded");
                      }}>
                      Refund
                    </Button>
                  ) : null}
                </Td>
              </tr>
            ))}
          </Table>
        </>
      ) : null}
      <p className="mt-6 text-xs text-gray-400">Signed in as {me?.name}</p>
    </>
  );
}

type Run = (fn: () => Promise<unknown>, msg: string) => Promise<void>;

function Profile({ m, onSaved, canEdit }: { m: MemberDetail; onSaved: () => void; canEdit: boolean }) {
  const [f, setF] = useState({ name: m.name, phone: m.phone, email: m.email ?? "", emergency_contact: "", health_notes: m.health_notes ?? "" });
  const { error, ok, run } = useAction();
  return (
    <Card title="Profile">
      <div className="space-y-3">
        <Input label="Name" value={f.name} disabled={!canEdit} onChange={(e) => setF({ ...f, name: e.target.value })} />
        <Input label="Phone" value={f.phone} disabled={!canEdit} onChange={(e) => setF({ ...f, phone: e.target.value })} />
        <Input label="Email" value={f.email} disabled={!canEdit} onChange={(e) => setF({ ...f, email: e.target.value })} />
        <Input label="Health notes" value={f.health_notes} disabled={!canEdit} onChange={(e) => setF({ ...f, health_notes: e.target.value })} />
        <p className="text-sm text-gray-500">Joined {niceDate(m.join_date)} · {m.user_id ? "has app login" : "no app login"}</p>
        <Alert error={error} ok={ok} />
        {canEdit ? (
          <Button
            kind="secondary"
            onClick={() =>
              run(async () => {
                await api.put(`/members/${m.id}`, { name: f.name, phone: f.phone, email: f.email || null, health_notes: f.health_notes || null });
                onSaved();
              })
            }>
            Save profile
          </Button>
        ) : null}
      </div>
    </Card>
  );
}

function Sell({ memberId, plans, canDiscount, run }: { memberId: number; plans: Plan[]; canDiscount: boolean; run: Run }) {
  const [planId, setPlanId] = useState("");
  const [start, setStart] = useState("");
  const [discount, setDiscount] = useState("");
  const [note, setNote] = useState("");
  return (
    <Card title="Sell / renew a plan">
      <div className="space-y-3">
        <Select label="Plan" value={planId} onChange={(e) => setPlanId(e.target.value)}>
          <option value="">Choose…</option>
          {plans.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name} — {p.duration_days} days — {rupees(p.price_paise)}
              {p.joining_fee_paise ? ` (+${rupees(p.joining_fee_paise)} joining, first time)` : ""}
            </option>
          ))}
        </Select>
        <Input label="Start date (empty = today / after current plan)" type="date" value={start} onChange={(e) => setStart(e.target.value)} />
        {canDiscount ? <Input label="Discount (₹)" inputMode="decimal" value={discount} onChange={(e) => setDiscount(e.target.value)} /> : null}
        <Input label="Note" value={note} onChange={(e) => setNote(e.target.value)} />
        <Button
          disabled={!planId}
          onClick={() =>
            run(
              () =>
                api.post("/memberships", {
                  member_id: memberId,
                  plan_id: Number(planId),
                  start_date: start || undefined,
                  discount_paise: discount ? toPaise(discount) ?? 0 : 0,
                  note: note || undefined,
                }),
              "Plan added — now take the payment",
            )
          }>
          Add plan
        </Button>
      </div>
    </Card>
  );
}

function TakePayment({ ms, planName, run }: { ms: Membership; planName: string; run: Run }) {
  const { gym } = useAuth();
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState("cash");
  const [link, setLink] = useState<string | null>(null);
  const [showQr, setShowQr] = useState(false);
  return (
    <Card title={`Balance due: ${rupees(ms.balance_paise)}`} className="ring-2 ring-amber-300">
      <p className="mb-3 text-sm text-gray-600">{planName} · {ms.status.replace("_", " ")}</p>
      <div className="grid grid-cols-2 gap-3">
        <Input label="Amount (₹)" inputMode="decimal" placeholder={String(ms.balance_paise / 100)} value={amount} onChange={(e) => setAmount(e.target.value)} />
        <Select label="Method" value={method} onChange={(e) => setMethod(e.target.value)}>
          <option value="cash">Cash</option>
          <option value="upi">UPI</option>
          <option value="card">Card</option>
        </Select>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button
          onClick={() => {
            const p = amount ? toPaise(amount) : ms.balance_paise;
            if (!p) return;
            setAmount("");
            return run(() => api.post("/payments", { membership_id: ms.id, method, amount_paise: p }), "Payment recorded");
          }}>
          Record payment
        </Button>
        {gym?.online_payments ? <Button
          kind="secondary"
          onClick={() =>
            run(async () => {
              const l = await api.post<PayLink>(`/memberships/${ms.id}/pay-link`);
              setLink(l.url);
              await navigator.clipboard?.writeText(l.url).catch(() => {});
            }, "Payment link copied")
          }>
          Online payment link
        </Button> : null}
        {gym?.upi_payments ? (
          <Button kind="secondary" onClick={() => setShowQr(!showQr)}>{showQr ? "Hide UPI QR" : "Show UPI QR"}</Button>
        ) : null}
      </div>
      {showQr ? <UpiQr membershipId={ms.id} amountPaise={amount ? toPaise(amount) ?? undefined : undefined} /> : null}
      {link ? <p className="mt-2 break-all text-xs text-gray-500">{link}</p> : null}
    </Card>
  );
}

function Lifecycle({ ms, run }: { ms: Membership; run: Run }) {
  const [days, setDays] = useState("");
  return (
    <div className="mt-3 flex flex-wrap items-end gap-2 border-t pt-3">
      {ms.status === "active" && !ms.frozen_from ? (
        <>
          <Input label="Freeze days" className="w-28" inputMode="numeric" value={days} onChange={(e) => setDays(e.target.value)} />
          <Button small kind="secondary" disabled={!days} onClick={() => run(() => api.post(`/memberships/${ms.id}/freeze`, { days: Number(days) }), "Frozen")}>
            Freeze
          </Button>
        </>
      ) : null}
      {ms.frozen_from ? (
        <Button small kind="secondary" onClick={() => run(() => api.post(`/memberships/${ms.id}/unfreeze`), "Unfrozen")}>Unfreeze</Button>
      ) : null}
      <Button
        small
        kind="danger"
        onClick={() => {
          const reason = prompt("Why cancel this membership?");
          if (reason) return run(() => api.post(`/memberships/${ms.id}/cancel`, { reason }), "Cancelled");
        }}>
        Cancel membership
      </Button>
    </div>
  );
}

function AssignTrainer({ memberId, trainers, run }: { memberId: number; trainers: Staff[]; run: Run }) {
  const [tid, setTid] = useState("");
  return (
    <Card title="Personal trainer">
      <div className="flex items-end gap-2">
        <Select className="flex-1" label="Trainer" value={tid} onChange={(e) => setTid(e.target.value)}>
          <option value="">Choose…</option>
          {trainers.map((t) => (
            <option key={t.id} value={t.id}>{t.name}</option>
          ))}
        </Select>
        <Button disabled={!tid} onClick={() => run(() => api.post("/trainer-assignments", { member_id: memberId, trainer_id: Number(tid) }), "Trainer assigned")}>
          Assign
        </Button>
      </div>
    </Card>
  );
}


function PTSection({ memberId, subs, pkgs, trainers, run }: { memberId: number; subs: PTSub[]; pkgs: PTPackage[]; trainers: Staff[]; run: Run }) {
  const { can } = useAuth();
  const [pkg, setPkg] = useState("");
  const [trainer, setTrainer] = useState("");
  const [discount, setDiscount] = useState("");
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState("cash");
  if (!subs.length && !(can("memberships:sell") && pkgs.length)) return null;
  return (
    <Card title="Personal training" className="mt-4">
      {subs.length ? (
        <Table head={["Package", "Trainer", "Sessions", "Valid", "Paid / due", "Status", ""]}>
          {subs.map((s) => (
            <tr key={s.id}>
              <Td className="font-semibold">{s.package_name}</Td>
              <Td>{s.trainer_name ?? "-"}</Td>
              <Td>
                <b>{s.sessions_left}</b> left of {s.sessions_total}
              </Td>
              <Td>
                {niceDate(s.start_date)} – {niceDate(s.end_date)}
              </Td>
              <Td className={s.balance_paise ? "font-bold text-amber-700" : ""}>
                {rupees(s.paid_paise)} / {rupees(s.amount_due_paise)}
              </Td>
              <Td>
                <Badge status={s.status === "active" ? "active" : s.status === "completed" ? "paid" : "expired"} label={s.status} />
              </Td>
              <Td className="space-x-1 whitespace-nowrap">
                {s.status === "active" && can("memberships:sell") ? (
                  <Button small kind="ok" onClick={() => run(() => api.post(`/pt/subscriptions/${s.id}/sessions`), "Session marked")}>
                    Mark session
                  </Button>
                ) : null}
                {s.balance_paise > 0 && s.status !== "cancelled" && can("payments:take") ? (
                  <Button small onClick={() => {
                    const p = amount ? toPaise(amount) : s.balance_paise;
                    if (!p) return;
                    setAmount("");
                    return run(() => api.post("/payments", { pt_subscription_id: s.id, method, amount_paise: p }), "Payment recorded");
                  }}>
                    Take {amount ? `₹${amount}` : rupees(s.balance_paise)}
                  </Button>
                ) : null}
              </Td>
            </tr>
          ))}
        </Table>
      ) : null}
      {subs.some((s) => s.balance_paise > 0 && s.status !== "cancelled") && can("payments:take") ? (
        <div className="mt-3 flex flex-wrap gap-3">
          <Input className="w-36" label="PT amount (₹, empty = all)" inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} />
          <Select label="Method" value={method} onChange={(e) => setMethod(e.target.value)}>
            <option value="cash">Cash</option>
            <option value="upi">UPI</option>
            <option value="card">Card</option>
          </Select>
        </div>
      ) : null}
      {can("memberships:sell") && pkgs.length ? (
        <div className="mt-4 flex flex-wrap items-end gap-3 border-t pt-4">
          <Select label="Sell package" value={pkg} onChange={(e) => setPkg(e.target.value)}>
            <option value="">Choose…</option>
            {pkgs.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} — {p.sessions} sessions / {p.validity_days} days — {rupees(p.price_paise)}
              </option>
            ))}
          </Select>
          <Select label="Trainer" value={trainer} onChange={(e) => setTrainer(e.target.value)}>
            <option value="">Any / later</option>
            {trainers.map((t) => (
              <option key={t.id} value={t.id}>{t.name}</option>
            ))}
          </Select>
          {can("memberships:manage") ? <Input className="w-32" label="Discount (₹)" inputMode="decimal" value={discount} onChange={(e) => setDiscount(e.target.value)} /> : null}
          <Button disabled={!pkg} onClick={() => run(() => api.post("/pt/subscriptions", {
            member_id: memberId, package_id: Number(pkg), trainer_id: trainer ? Number(trainer) : null,
            discount_paise: discount ? toPaise(discount) ?? 0 : 0,
          }), "PT package added — take the payment above")}>
            Sell
          </Button>
        </div>
      ) : null}
    </Card>
  );
}

function CardSection({ memberId, run }: { memberId: number; run: Run }) {
  const [card, setCard] = useState<CardData | null>(null);
  return (
    <Card title="ID card">
      <div className="flex flex-wrap items-start gap-6">
        {card ? <IdCard card={card} /> : null}
        <div className="space-y-2 text-sm text-gray-600">
          <p>The member&apos;s app shows a card with a QR that changes daily. A printed card has its own QR, which works until reissued.</p>
          <div className="flex flex-wrap gap-2">
            <Button kind="secondary" onClick={async () => setCard((await api.post<CardData[]>("/cards", { member_ids: [memberId] }))[0])}>Preview</Button>
            <Link className="rounded-lg bg-brand px-4 py-2 font-semibold text-on-brand" href={`/cards/?ids=${memberId}`} target="_blank" rel="noopener">Print card</Link>
            <Button kind="danger" onClick={() => {
              if (confirm("Reissue this card? The old printed card stops working immediately.")) {
                return run(async () => setCard(await api.post<CardData>(`/members/${memberId}/card/reissue`)), "Card reissued — print the new one");
              }
            }}>Reissue (lost card)</Button>
          </div>
        </div>
      </div>
    </Card>
  );
}

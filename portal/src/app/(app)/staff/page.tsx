"use client";
import { useState } from "react";

import { ResetResult, TempPasswordCard } from "@/components/temp-password";
import { Alert, Badge, Button, Card, Input, Loading, Modal, PageTitle, Select, Table, Td, useAction, useLoad } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { rupees, toPaise } from "@/lib/format";
import type { PayrollRow, Staff, StaffAttendance } from "@/lib/types";

const thisMonth = () => new Date().toISOString().slice(0, 7);

export default function StaffPage() {
  const { can, gym } = useAuth();
  const [reset, setReset] = useState<ResetResult | null>(null);
  const [month, setMonth] = useState(thisMonth());
  const staff = useLoad(() => api.get<Staff[]>("/staff"));
  const att = useLoad(() => api.get<StaffAttendance[]>(`/staff/attendance?month=${month}`), [month]);
  const payroll = useLoad(() => (can("payroll:manage") ? api.get<PayrollRow[]>(`/payroll?month=${month}`) : Promise.resolve<PayrollRow[]>([])), [month]);
  const act = useAction();
  const [adding, setAdding] = useState(false);
  const [newCreds, setNewCreds] = useState<string | null>(null);
  const [nf, setNf] = useState({ login_id: "", name: "", role: "front_desk" });
  const [mark, setMark] = useState({ user_id: "", day: new Date().toISOString().slice(0, 10), status: "present" });

  const people = staff.data ?? [];
  const nameOf = (id: number) => people.find((p) => p.id === id)?.name ?? `#${id}`;
  const countBy = (uid: number, st: string) => att.data?.filter((a) => a.user_id === uid && a.status === st).length ?? 0;

  return (
    <>
      <PageTitle title="Staff & payroll">
        <Input type="month" value={month} onChange={(e) => setMonth(e.target.value)} />
        {can("staff:manage") ? <Button onClick={() => setAdding(true)}>+ Add staff</Button> : null}
      </PageTitle>
      <Alert error={staff.error ?? att.error ?? payroll.error ?? act.error} ok={act.ok} />
      {reset ? <TempPasswordCard result={reset} gymCode={gym?.code} onClose={() => setReset(null)} /> : null}

      {can("staff:manage") ? (
        <Card title="Team">
          {!staff.data ? (
            <Loading />
          ) : (
            <Table head={["Name", "Login", "Role", `Present (${month})`, "Leave", "Monthly salary", "Access"]}>
              {people.filter((p) => p.role !== "owner").map((p) => (
                <tr key={p.id}>
                  <Td className={p.active ? "font-semibold" : "font-semibold text-gray-400 line-through"}>{p.name}</Td>
                  <Td>{p.login_id}</Td>
                  <Td>
                    <Badge status="new" label={p.role.replace("_", " ")} />
                  </Td>
                  <Td>{countBy(p.id, "present") + countBy(p.id, "half") / 2}</Td>
                  <Td>{countBy(p.id, "leave")}</Td>
                  <Td>
                    {can("payroll:manage") ? (
                      <SalaryInput onSave={(paise) => act.run(() => api.put(`/staff/${p.id}/salary`, { monthly_paise: paise, paid_leaves_per_month: 2 }), "Salary saved")} />
                    ) : (
                      "-"
                    )}
                  </Td>
                  <Td className="space-x-1 whitespace-nowrap">
                    {p.active ? (
                      <Button
                        small
                        kind="secondary"
                        onClick={() => {
                          if (!confirm(`Reset ${p.name}'s password? They'll be signed out and get a temporary password.`)) return;
                          act.run(async () => setReset(await api.post<ResetResult>(`/staff/${p.id}/reset-password`, {})));
                        }}>
                        Reset password
                      </Button>
                    ) : null}
                    {p.active ? (
                      <Button
                        small
                        kind="secondary"
                        onClick={() => {
                          if (!confirm(`Remove ${p.name}'s access? They are signed out at once. Their history stays.`)) return;
                          act.run(async () => { await api.put(`/staff/${p.id}/active`, { active: false }); await staff.reload(); }, "Access removed");
                        }}>
                        Remove access
                      </Button>
                    ) : (
                      <Button small kind="secondary" onClick={() => act.run(async () => { await api.put(`/staff/${p.id}/active`, { active: true }); await staff.reload(); }, "Access restored")}>
                        Restore
                      </Button>
                    )}
                  </Td>
                </tr>
              ))}
            </Table>
          )}
        </Card>
      ) : null}

      <Card title="Mark attendance">
        <div className="flex flex-wrap items-end gap-3">
          <Select label="Staff" value={mark.user_id} onChange={(e) => setMark({ ...mark, user_id: e.target.value })}>
            <option value="">Choose…</option>
            {people.filter((p) => p.role !== "owner").map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </Select>
          <Input label="Day" type="date" value={mark.day} onChange={(e) => setMark({ ...mark, day: e.target.value })} />
          <Select label="Status" value={mark.status} onChange={(e) => setMark({ ...mark, status: e.target.value })}>
            <option value="present">Present</option>
            <option value="half">Half day</option>
            <option value="leave">Leave</option>
            <option value="absent">Absent</option>
          </Select>
          <Button
            disabled={!mark.user_id}
            onClick={() => act.run(async () => { await api.post("/staff/attendance/mark", { ...mark, user_id: Number(mark.user_id) }); await att.reload(); }, "Attendance saved")}>
            Save
          </Button>
        </div>
        <p className="mt-2 text-xs text-gray-500">Staff can also check in and out themselves from the mobile app.</p>
      </Card>

      {can("payroll:manage") ? (
        <Card title={`Payroll — ${month}`}>
          <Button
            kind="secondary"
            onClick={() => act.run(async () => { await api.post("/payroll/run", { month }); await payroll.reload(); }, "Payroll calculated")}>
            Calculate payroll
          </Button>
          <p className="my-2 text-xs text-gray-500">
            Days without attendance count as absent. Weekly offs come from Settings. Paid rows are never recalculated.
          </p>
          {payroll.data?.length ? (
            <Table head={["Staff", "Working days", "Present", "Leave", "Gross", "Deductions", "Bonus", "Net", "Status", ""]}>
              {payroll.data.map((p) => (
                <tr key={p.id}>
                  <Td className="font-semibold">{nameOf(p.user_id)}</Td>
                  <Td>{p.working_days}</Td>
                  <Td>{p.present_days}</Td>
                  <Td>{p.leave_days}</Td>
                  <Td>{rupees(p.gross_paise)}</Td>
                  <Td>{rupees(p.deductions_paise)}</Td>
                  <Td>{rupees(p.bonus_paise)}</Td>
                  <Td className="font-bold">{rupees(p.net_paise)}</Td>
                  <Td>
                    <Badge status={p.status} />
                  </Td>
                  <Td className="space-x-1 whitespace-nowrap">
                    {p.status === "draft" ? (
                      <>
                        <Button small kind="secondary" onClick={() => {
                          const b = prompt("Bonus (₹)", String(p.bonus_paise / 100));
                          if (b !== null) return act.run(async () => { await api.put(`/payroll/${p.id}`, { bonus_paise: toPaise(b) ?? 0 }); await payroll.reload(); });
                        }}>Bonus</Button>
                        <Button small kind="ok" onClick={() => {
                          if (confirm(`Mark ${rupees(p.net_paise)} as paid to ${nameOf(p.user_id)}?`))
                            return act.run(async () => { await api.post(`/payroll/${p.id}/pay`); await payroll.reload(); }, "Marked paid");
                        }}>Mark paid</Button>
                      </>
                    ) : null}
                  </Td>
                </tr>
              ))}
            </Table>
          ) : null}
        </Card>
      ) : null}

      <Modal open={adding} onClose={() => setAdding(false)} title="Add staff">
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            act.run(async () => {
              const r = await api.post<{ temp_password: string }>("/staff", nf);
              setNewCreds(`${nf.name}: login ${nf.login_id}, temporary password ${r.temp_password}`);
              setAdding(false);
              setNf({ login_id: "", name: "", role: "front_desk" });
              await staff.reload();
            }, "Staff added");
          }}>
          <Input label="Name" value={nf.name} onChange={(e) => setNf({ ...nf, name: e.target.value })} required />
          <Input label="Login ID (e.g. phone)" value={nf.login_id} onChange={(e) => setNf({ ...nf, login_id: e.target.value })} required />
          <Select label="Role" value={nf.role} onChange={(e) => setNf({ ...nf, role: e.target.value })}>
            <option value="front_desk">Front desk</option>
            <option value="trainer">Trainer</option>
            <option value="manager">Manager</option>
          </Select>
          <Alert error={act.error} />
          <Button type="submit">Save</Button>
        </form>
      </Modal>
      <Modal open={!!newCreds} onClose={() => setNewCreds(null)} title="Share these details once">
        <p className="rounded-lg bg-amber-50 p-3 font-mono text-sm">{newCreds}</p>
      </Modal>
    </>
  );
}

function SalaryInput({ onSave }: { onSave: (paise: number) => unknown }) {
  const [v, setV] = useState("");
  return (
    <div className="flex gap-1">
      <input className="w-28 rounded border px-2 py-1" placeholder="₹ / month" inputMode="decimal" value={v} onChange={(e) => setV(e.target.value)} />
      <Button small kind="secondary" disabled={!v} onClick={() => onSave(toPaise(v) ?? 0)}>Set</Button>
    </div>
  );
}

"use client";
import { useState } from "react";

import { ResetResult, TempPasswordCard } from "@/components/temp-password";
import { Alert, Badge, Button, Input, Loading, Modal, PageTitle, Select, Table, Td, useAction, useLoad } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { AdminGym } from "@/lib/types";

export default function AdminPage() {
  const { me } = useAuth();
  const { data, error, reload } = useLoad(() => api.get<AdminGym[]>("/admin/gyms"));
  const act = useAction();
  const [open, setOpen] = useState(false);
  const [creds, setCreds] = useState<string | null>(null);
  const [reset, setReset] = useState<(ResetResult & { gym: string }) | null>(null);
  const [f, setF] = useState({ code: "", name: "", phone: "", owner_login_id: "", owner_name: "", saas_plan_code: "starter" });

  if (me?.role !== "super_admin") return <Alert error="Platform admins only" />;
  return (
    <>
      <PageTitle title="Gyms">
        <Button onClick={() => setOpen(true)}>+ Onboard gym</Button>
      </PageTitle>
      <Alert error={error ?? act.error} ok={act.ok} />
      {reset ? <TempPasswordCard result={reset} gymCode={reset.gym} onClose={() => setReset(null)} /> : null}
      {!data ? (
        <Loading />
      ) : (
        <Table head={["Code", "Name", "Phone", "Plan", "Status", ""]} empty={data.length === 0}>
          {data.map((g) => (
            <tr key={g.id}>
              <Td className="font-mono">{g.code}</Td>
              <Td className="font-semibold">{g.name}</Td>
              <Td>{g.phone ?? "-"}</Td>
              <Td className="capitalize">{g.saas_plan_code ?? "-"}</Td>
              <Td>
                <Badge status={g.suspended ? "expired" : "active"} label={g.suspended ? "suspended" : "active"} />
              </Td>
              <Td className="space-x-1 whitespace-nowrap">
                <Button small kind={g.suspended ? "ok" : "danger"}
                  onClick={() => act.run(async () => { await api.patch(`/admin/gyms/${g.id}`, { suspended: !g.suspended }); await reload(); })}>
                  {g.suspended ? "Reactivate" : "Suspend"}
                </Button>
                <Button small kind="secondary"
                  onClick={() => act.run(async () => { await api.patch(`/admin/gyms/${g.id}`, { saas_plan_code: g.saas_plan_code === "pro" ? "starter" : "pro" }); await reload(); })}>
                  Switch plan
                </Button>
                <Button small kind="secondary"
                  onClick={() => {
                    if (!confirm(`Reset the owner's password for ${g.name}? They'll be signed out and get a temporary password.`)) return;
                    act.run(async () => setReset({ ...(await api.post<ResetResult>(`/admin/gyms/${g.id}/reset-owner-password`, {})), gym: g.code }));
                  }}>
                  Reset owner password
                </Button>
              </Td>
            </tr>
          ))}
        </Table>
      )}
      <Modal open={open} onClose={() => setOpen(false)} title="Onboard a gym">
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            act.run(async () => {
              const r = await api.post<{ owner_login_id: string; owner_temp_password: string }>("/admin/gyms", { ...f, phone: f.phone || null });
              setCreds(`Gym code: ${f.code}\nOwner login: ${r.owner_login_id}\nTemporary password: ${r.owner_temp_password}`);
              setOpen(false);
              await reload();
            }, "Gym created");
          }}>
          <Input label="Gym code (lowercase, used at login)" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value.toLowerCase() })} required pattern="[a-z0-9][a-z0-9-]*" />
          <Input label="Gym name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} required />
          <Input label="Phone" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} />
          <Input label="Owner name" value={f.owner_name} onChange={(e) => setF({ ...f, owner_name: e.target.value })} required />
          <Input label="Owner login ID (e.g. phone)" value={f.owner_login_id} onChange={(e) => setF({ ...f, owner_login_id: e.target.value })} required />
          <Select label="Plan" value={f.saas_plan_code} onChange={(e) => setF({ ...f, saas_plan_code: e.target.value })}>
            <option value="starter">Starter (up to 200 members)</option>
            <option value="pro">Pro (unlimited, classes & programs)</option>
          </Select>
          <Alert error={act.error} />
          <Button type="submit">Create gym</Button>
        </form>
      </Modal>
      <Modal open={!!creds} onClose={() => setCreds(null)} title="Share with the gym owner (shown once)">
        <pre className="rounded-lg bg-amber-50 p-3 text-sm">{creds}</pre>
      </Modal>
    </>
  );
}

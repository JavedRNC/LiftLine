"use client";
import Link from "next/link";
import { useState } from "react";

import { Alert, Badge, Button, Input, Loading, Modal, PageTitle, Select, Table, Td, useAction, useLoad } from "@/components/ui";
import { api } from "@/lib/api";
import type { Lead, MemberCreated } from "@/lib/types";

export default function LeadsPage() {
  const [status, setStatus] = useState("");
  const { data, error, reload } = useLoad(() => api.get<Lead[]>(`/leads${status ? `?status=${status}` : ""}`), [status]);
  const followUps = useLoad(() => api.get<Lead[]>("/leads/follow-ups"));
  const [open, setOpen] = useState(false);
  const [creds, setCreds] = useState<MemberCreated | null>(null);
  const act = useAction();
  const [f, setF] = useState({ name: "", phone: "", source: "walk-in", interest: "", follow_up_on: "", notes: "" });

  const update = (l: Lead, body: Partial<Lead>) => act.run(async () => { await api.put(`/leads/${l.id}`, body); await reload(); await followUps.reload(); });

  return (
    <>
      <PageTitle title="Enquiries">
        <Select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All</option>
          <option value="new">New</option>
          <option value="trial">Trial</option>
          <option value="converted">Converted</option>
          <option value="lost">Lost</option>
        </Select>
        <Button onClick={() => setOpen(true)}>+ Add enquiry</Button>
      </PageTitle>
      {followUps.data?.length ? (
        <p className="mb-3 rounded-lg bg-amber-50 px-3 py-2 text-amber-800">
          <b>{followUps.data.length}</b> follow-up(s) due: {followUps.data.map((l) => l.name).join(", ")}
        </p>
      ) : null}
      <Alert error={error ?? act.error} ok={act.ok} />
      {!data ? (
        <Loading />
      ) : (
        <Table head={["Name", "Phone", "Source", "Interest", "Follow up", "Status", ""]} empty={data.length === 0}>
          {data.map((l) => (
            <tr key={l.id}>
              <Td className="font-semibold">
                {l.member_id ? <Link className="text-brand hover:underline" href={`/members/view/?id=${l.member_id}`}>{l.name}</Link> : l.name}
                {l.notes ? <div className="text-xs font-normal text-gray-500">{l.notes}</div> : null}
              </Td>
              <Td>{l.phone}</Td>
              <Td>{l.source ?? "-"}</Td>
              <Td>{l.interest ?? "-"}</Td>
              <Td>
                {l.status === "converted" || l.status === "lost" ? (
                  "-"
                ) : (
                  <input type="date" className="rounded border px-2 py-1" defaultValue={l.follow_up_on ?? ""}
                    onBlur={(e) => e.target.value !== (l.follow_up_on ?? "") && update(l, { follow_up_on: e.target.value || null })} />
                )}
              </Td>
              <Td>
                <Badge status={l.status} />
              </Td>
              <Td className="space-x-1 whitespace-nowrap">
                {l.status === "new" ? <Button small kind="secondary" onClick={() => update(l, { status: "trial" })}>Trial</Button> : null}
                {l.status !== "converted" ? (
                  <Button small kind="ok" onClick={() => act.run(async () => { setCreds(await api.post<MemberCreated>(`/leads/${l.id}/convert`)); await reload(); })}>
                    Join
                  </Button>
                ) : null}
                {l.status === "new" || l.status === "trial" ? <Button small kind="danger" onClick={() => update(l, { status: "lost" })}>Lost</Button> : null}
              </Td>
            </tr>
          ))}
        </Table>
      )}
      <Modal open={open} onClose={() => setOpen(false)} title="New enquiry">
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            act.run(async () => {
              await api.post("/leads", { ...f, follow_up_on: f.follow_up_on || null, interest: f.interest || null, notes: f.notes || null });
              setOpen(false);
              setF({ name: "", phone: "", source: "walk-in", interest: "", follow_up_on: "", notes: "" });
              await reload();
            }, "Enquiry saved");
          }}>
          <Input label="Name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} required />
          <Input label="Phone" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} required />
          <Select label="Source" value={f.source} onChange={(e) => setF({ ...f, source: e.target.value })}>
            {["walk-in", "phone", "instagram", "referral", "website", "other"].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </Select>
          <Input label="Interested in" value={f.interest} onChange={(e) => setF({ ...f, interest: e.target.value })} />
          <Input label="Follow up on" type="date" value={f.follow_up_on} onChange={(e) => setF({ ...f, follow_up_on: e.target.value })} />
          <Input label="Notes" value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} />
          <Alert error={act.error} />
          <Button type="submit">Save</Button>
        </form>
      </Modal>
      <Modal open={!!creds} onClose={() => setCreds(null)} title="Member created">
        {creds ? (
          <div className="space-y-2">
            <p>{creds.member.name} is now a member.</p>
            {creds.temp_password ? (
              <p className="rounded-lg bg-amber-50 p-3 text-sm">
                App login <b>{creds.login_id}</b>, temporary password <b className="font-mono">{creds.temp_password}</b> (shown once)
              </p>
            ) : null}
            <Link className="font-semibold text-brand" href={`/members/view/?id=${creds.member.id}`}>Sell a plan →</Link>
          </div>
        ) : null}
      </Modal>
    </>
  );
}

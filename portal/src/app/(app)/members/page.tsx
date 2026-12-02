"use client";
import Link from "next/link";
import { FormEvent, useState } from "react";

import { Alert, Badge, Button, Input, Loading, Modal, PageTitle, Select, Table, Td, useAction, useLoad } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { niceDate } from "@/lib/format";
import type { Member, MemberCreated, Page } from "@/lib/types";

export default function MembersPage() {
  const { can } = useAuth();
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [inactive, setInactive] = useState(false);
  const [adding, setAdding] = useState(false);
  const [created, setCreated] = useState<MemberCreated | null>(null);
  const { data, error, reload } = useLoad(
    () => api.get<Page<Member>>(`/members?page=${page}&page_size=25&include_inactive=${inactive}${query ? `&q=${encodeURIComponent(query)}` : ""}`),
    [page, query, inactive],
  );
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <>
      <PageTitle title="Members">
        {can("members:edit") ? (
          <>
            <Link className="rounded-lg px-4 py-2 font-semibold ring-1 ring-gray-300 hover:bg-gray-50" href="/cards/" target="_blank">
              Print all ID cards
            </Link>
            <Button onClick={() => setAdding(true)}>+ Add member</Button>
          </>
        ) : null}
      </PageTitle>
      <form
        className="mb-4 flex flex-wrap items-end gap-3"
        onSubmit={(e: FormEvent) => {
          e.preventDefault();
          setPage(1);
          setQuery(q.trim());
        }}>
        <Input className="w-72" placeholder="Search name or phone" value={q} onChange={(e) => setQ(e.target.value)} />
        <Button type="submit" kind="secondary">Search</Button>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={inactive} onChange={(e) => setInactive(e.target.checked)} /> Show removed
        </label>
      </form>
      <Alert error={error} />
      {!data ? (
        error ? null : <Loading />
      ) : (
        <>
          <Table head={["No.", "Name", "Phone", "Email", "Joined", ""]} empty={data.items.length === 0}>
            {data.items.map((m) => (
              <tr key={m.id} className="hover:bg-gray-50">
                <Td className="text-gray-500">{m.member_no ?? "-"}</Td>
                <Td>
                  <Link className="font-semibold text-brand hover:underline" href={`/members/view/?id=${m.id}`}>
                    {m.name}
                  </Link>
                </Td>
                <Td>{m.phone}</Td>
                <Td>{m.email ?? "-"}</Td>
                <Td>{niceDate(m.join_date)}</Td>
                <Td>{m.active ? null : <Badge status="cancelled" label="removed" />}</Td>
              </tr>
            ))}
          </Table>
          <div className="mt-4 flex items-center gap-3 text-sm">
            <Button small kind="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>‹ Prev</Button>
            Page {page} of {pages} · {data.total} members
            <Button small kind="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next ›</Button>
          </div>
        </>
      )}
      <AddMember
        open={adding}
        onClose={() => setAdding(false)}
        onCreated={(c) => {
          setAdding(false);
          setCreated(c);
          reload();
        }}
      />
      <Modal open={!!created} onClose={() => setCreated(null)} title="Member added">
        {created ? (
          <div className="space-y-3">
            <p className="font-semibold">{created.member.name}</p>
            {created.login_id ? (
              <div className="rounded-lg bg-amber-50 p-3 text-sm">
                App login: <b>{created.login_id}</b>
                <br />
                Temporary password (shown once): <b className="font-mono text-lg">{created.temp_password}</b>
              </div>
            ) : null}
            <Link className="inline-block font-semibold text-brand" href={`/members/view/?id=${created.member.id}`}>
              Open member → sell a plan
            </Link>
          </div>
        ) : null}
      </Modal>
    </>
  );
}

function AddMember({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: (c: MemberCreated) => void }) {
  const [f, setF] = useState({ name: "", phone: "", email: "", gender: "male", dob: "", emergency_contact: "", referral_code: "", create_login: true });
  const { error, run } = useAction();
  const set = (k: string, v: string | boolean) => setF((p) => ({ ...p, [k]: v }));
  return (
    <Modal open={open} onClose={onClose} title="Add member">
      <form
        className="space-y-3"
        onSubmit={(e) => {
          e.preventDefault();
          run(async () => {
            const body = { ...f, email: f.email || undefined, dob: f.dob || undefined, emergency_contact: f.emergency_contact || undefined, referral_code: f.referral_code.trim() || undefined };
            onCreated(await api.post<MemberCreated>("/members", body));
            setF({ name: "", phone: "", email: "", gender: "male", dob: "", emergency_contact: "", referral_code: "", create_login: true });
          });
        }}>
        <Input label="Name" value={f.name} onChange={(e) => set("name", e.target.value)} required />
        <Input label="Phone" value={f.phone} onChange={(e) => set("phone", e.target.value)} required inputMode="tel" />
        <Input label="Email" type="email" value={f.email} onChange={(e) => set("email", e.target.value)} />
        <div className="grid grid-cols-2 gap-3">
          <Select label="Gender" value={f.gender} onChange={(e) => set("gender", e.target.value)}>
            <option value="male">Male</option>
            <option value="female">Female</option>
            <option value="other">Other</option>
          </Select>
          <Input label="Date of birth" type="date" value={f.dob} onChange={(e) => set("dob", e.target.value)} />
        </div>
        <Input label="Emergency contact" value={f.emergency_contact} onChange={(e) => set("emergency_contact", e.target.value)} />
        <Input label="Referred by — referral code (optional)" value={f.referral_code} onChange={(e) => set("referral_code", e.target.value.toUpperCase())} />
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={f.create_login} onChange={(e) => set("create_login", e.target.checked)} /> Create app login (phone number)
        </label>
        <Alert error={error} />
        <Button type="submit">Save</Button>
      </form>
    </Modal>
  );
}

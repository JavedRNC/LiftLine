"use client";
import { useState } from "react";

import { Alert, Badge, Button, Input, Loading, Modal, PageTitle, Select, Table, Td, useAction, useLoad } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { niceDateTime } from "@/lib/format";
import type { Booking, ClassItem, Staff } from "@/lib/types";

function localToIso(date: string, time: string) {
  // Browser local time -> ISO with offset (the API requires a timezone).
  return new Date(`${date}T${time}:00`).toISOString();
}

export default function ClassesPage() {
  const { can } = useAuth();
  const { data, error, reload } = useLoad(() => api.get<ClassItem[]>("/classes?include_cancelled=true"));
  const trainers = useLoad(() => (can("staff:manage") ? api.get<Staff[]>("/staff") : Promise.resolve<Staff[]>([])));
  const [open, setOpen] = useState(false);
  const [roster, setRoster] = useState<{ c: ClassItem; rows: Booking[] } | null>(null);
  const act = useAction();
  const [f, setF] = useState({ title: "", trainer_id: "", date: "", start: "07:00", end: "08:00", capacity: "20", room: "", repeat: "0" });

  return (
    <>
      <PageTitle title="Classes">
        <Button onClick={() => setOpen(true)}>+ Schedule class</Button>
      </PageTitle>
      <Alert error={error ?? act.error} ok={act.ok} />
      {!data ? (
        <Loading />
      ) : (
        <Table head={["When", "Class", "Trainer", "Room", "Booked", "Waitlist", ""]} empty={data.length === 0}>
          {data.map((c) => (
            <tr key={c.id} className={c.cancelled ? "opacity-50" : ""}>
              <Td>{niceDateTime(c.starts_at)}</Td>
              <Td className="font-semibold">
                {c.title} {c.cancelled ? <Badge status="cancelled" /> : null}
              </Td>
              <Td>{c.trainer_name ?? "-"}</Td>
              <Td>{c.room ?? "-"}</Td>
              <Td>
                {c.booked}/{c.capacity}
              </Td>
              <Td>{c.waitlist}</Td>
              <Td className="space-x-2 whitespace-nowrap">
                <Button small kind="secondary" onClick={async () => setRoster({ c, rows: await api.get<Booking[]>(`/classes/${c.id}/bookings`) })}>
                  Roster
                </Button>
                {!c.cancelled ? (
                  <Button
                    small
                    kind="danger"
                    onClick={() => {
                      if (confirm(`Cancel ${c.title}? All bookings are cancelled.`))
                        return act.run(async () => { await api.del(`/classes/${c.id}`); await reload(); }, "Class cancelled");
                    }}>
                    Cancel
                  </Button>
                ) : null}
              </Td>
            </tr>
          ))}
        </Table>
      )}
      <Modal open={open} onClose={() => setOpen(false)} title="Schedule class">
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            act.run(async () => {
              await api.post("/classes", {
                title: f.title,
                trainer_id: f.trainer_id ? Number(f.trainer_id) : null,
                starts_at: localToIso(f.date, f.start),
                ends_at: localToIso(f.date, f.end),
                capacity: Number(f.capacity),
                room: f.room || null,
                repeat_weeks: Number(f.repeat),
              });
              setOpen(false);
              await reload();
            }, "Class scheduled");
          }}>
          <Input label="Title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} placeholder="Yoga, HIIT, Zumba…" required />
          <Select label="Trainer" value={f.trainer_id} onChange={(e) => setF({ ...f, trainer_id: e.target.value })}>
            <option value="">None</option>
            {trainers.data?.filter((s) => s.role === "trainer").map((t) => (
              <option key={t.id} value={t.id}>{t.name}</option>
            ))}
          </Select>
          <div className="grid grid-cols-3 gap-3">
            <Input label="Date" type="date" value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} required />
            <Input label="Start" type="time" value={f.start} onChange={(e) => setF({ ...f, start: e.target.value })} required />
            <Input label="End" type="time" value={f.end} onChange={(e) => setF({ ...f, end: e.target.value })} required />
            <Input label="Capacity" inputMode="numeric" value={f.capacity} onChange={(e) => setF({ ...f, capacity: e.target.value })} />
            <Input label="Room" value={f.room} onChange={(e) => setF({ ...f, room: e.target.value })} />
            <Select label="Repeat weekly" value={f.repeat} onChange={(e) => setF({ ...f, repeat: e.target.value })}>
              {[0, 1, 3, 7, 11].map((n) => (
                <option key={n} value={n}>{n === 0 ? "No" : `${n + 1} weeks`}</option>
              ))}
            </Select>
          </div>
          <Alert error={act.error} />
          <Button type="submit">Save</Button>
        </form>
      </Modal>
      <Modal open={!!roster} onClose={() => setRoster(null)} title={roster ? `${roster.c.title} — roster` : ""}>
        {roster?.rows.length ? (
          <ul className="divide-y">
            {roster.rows.map((b) => (
              <li key={b.id} className="flex justify-between py-2">
                {b.member_name} <Badge status={b.status} />
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-gray-500">No bookings yet</p>
        )}
      </Modal>
    </>
  );
}

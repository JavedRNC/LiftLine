"use client";
import { useState } from "react";

import { Alert, Badge, Button, Input, Loading, Modal, PageTitle, Table, Td, useAction, useLoad } from "@/components/ui";
import { api } from "@/lib/api";
import { rupees, toPaise } from "@/lib/format";
import type { Plan } from "@/lib/types";

type Form = { name: string; duration_days: string; price: string; joining: string; freeze: string; description: string };
const EMPTY: Form = { name: "", duration_days: "30", price: "", joining: "0", freeze: "0", description: "" };

export default function PlansPage() {
  const { data, error, reload } = useLoad(() => api.get<Plan[]>("/plans?include_inactive=true"));
  const [edit, setEdit] = useState<{ id: number | null; f: Form } | null>(null);
  const act = useAction();

  const save = () =>
    act.run(async () => {
      if (!edit) return;
      const f = edit.f;
      const body = {
        name: f.name,
        duration_days: Number(f.duration_days),
        price_paise: toPaise(f.price) ?? 0,
        joining_fee_paise: toPaise(f.joining) ?? 0,
        max_freeze_days: Number(f.freeze || 0),
        description: f.description || null,
        active: true,
      };
      if (edit.id) await api.put(`/plans/${edit.id}`, body);
      else await api.post("/plans", body);
      setEdit(null);
      await reload();
    });

  return (
    <>
      <PageTitle title="Membership plans">
        <Button onClick={() => setEdit({ id: null, f: EMPTY })}>+ New plan</Button>
      </PageTitle>
      <Alert error={error ?? act.error} ok={act.ok} />
      {!data ? (
        <Loading />
      ) : (
        <Table head={["Plan", "Duration", "Price", "Joining fee", "Freeze days", "Status", ""]} empty={data.length === 0}>
          {data.map((p) => (
            <tr key={p.id}>
              <Td className="font-semibold">{p.name}</Td>
              <Td>{p.duration_days} days</Td>
              <Td>{rupees(p.price_paise)}</Td>
              <Td>{rupees(p.joining_fee_paise)}</Td>
              <Td>{p.max_freeze_days}</Td>
              <Td>
                <Badge status={p.active ? "active" : "cancelled"} label={p.active ? "on sale" : "retired"} />
              </Td>
              <Td className="space-x-2 whitespace-nowrap">
                <Button
                  small
                  kind="secondary"
                  onClick={() =>
                    setEdit({
                      id: p.id,
                      f: {
                        name: p.name,
                        duration_days: String(p.duration_days),
                        price: String(p.price_paise / 100),
                        joining: String(p.joining_fee_paise / 100),
                        freeze: String(p.max_freeze_days),
                        description: "",
                      },
                    })
                  }>
                  Edit
                </Button>
                {p.active ? (
                  <Button small kind="danger" onClick={() => act.run(async () => { await api.del(`/plans/${p.id}`); await reload(); }, "Plan retired")}>
                    Retire
                  </Button>
                ) : null}
              </Td>
            </tr>
          ))}
        </Table>
      )}
      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? "Edit plan" : "New plan"}>
        {edit ? (
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); save(); }}>
            <Input label="Name" value={edit.f.name} onChange={(e) => setEdit({ ...edit, f: { ...edit.f, name: e.target.value } })} required />
            <div className="grid grid-cols-2 gap-3">
              <Input label="Duration (days)" inputMode="numeric" value={edit.f.duration_days} onChange={(e) => setEdit({ ...edit, f: { ...edit.f, duration_days: e.target.value } })} required />
              <Input label="Price (₹, incl. GST)" inputMode="decimal" value={edit.f.price} onChange={(e) => setEdit({ ...edit, f: { ...edit.f, price: e.target.value } })} required />
              <Input label="Joining fee (₹)" inputMode="decimal" value={edit.f.joining} onChange={(e) => setEdit({ ...edit, f: { ...edit.f, joining: e.target.value } })} />
              <Input label="Max freeze days" inputMode="numeric" value={edit.f.freeze} onChange={(e) => setEdit({ ...edit, f: { ...edit.f, freeze: e.target.value } })} />
            </div>
            <Input label="Description" value={edit.f.description} onChange={(e) => setEdit({ ...edit, f: { ...edit.f, description: e.target.value } })} />
            <Alert error={act.error} />
            <Button type="submit">Save</Button>
          </form>
        ) : null}
      </Modal>
    </>
  );
}

"use client";
import { Alert, Badge, Button, Loading, PageTitle, Table, Td, useAction, useLoad } from "@/components/ui";
import { api } from "@/lib/api";
import type { Reminder } from "@/lib/types";

const KIND: Record<string, string> = { expiry_soon: "Expiring soon", expired: "Expired", dues: "Dues", birthday: "Birthday" };

export default function RemindersPage() {
  const { data, error, reload } = useLoad(() => api.get<Reminder[]>("/reminders/pending"));
  const act = useAction();
  const queued = data?.filter((r) => r.status === "queued").length ?? 0;
  return (
    <>
      <PageTitle title="Today's reminders">
        <Button kind="secondary" onClick={() => act.run(async () => { await api.post("/reminders/run"); await reload(); }, "Reminders generated")}>
          Generate now
        </Button>
      </PageTitle>
      <p className="mb-3 text-gray-600">
        Generated automatically every morning. Click <b>Send</b> to open WhatsApp with the message ready, then press send there. {queued} left to send.
      </p>
      <Alert error={error ?? act.error} ok={act.ok} />
      {!data ? (
        <Loading />
      ) : (
        <Table head={["Member", "Type", "Message", "Status", ""]} empty={data.length === 0}>
          {data.map((r) => (
            <tr key={r.id}>
              <Td className="font-semibold">
                {r.member_name}
                <div className="text-xs font-normal text-gray-500">{r.phone}</div>
              </Td>
              <Td>{KIND[r.kind] ?? r.kind}</Td>
              <Td className="max-w-md text-xs text-gray-600">{r.message}</Td>
              <Td>
                <Badge status={r.status} />
              </Td>
              <Td>
                {r.status === "queued" && r.whatsapp_url ? (
                  <Button
                    small
                    kind="ok"
                    onClick={async () => {
                      window.open(r.whatsapp_url!, "_blank", "noopener");
                      await api.post(`/reminders/${r.id}/sent`);
                      await reload();
                    }}>
                    Send
                  </Button>
                ) : null}
              </Td>
            </tr>
          ))}
        </Table>
      )}
    </>
  );
}

"use client";
import { useState } from "react";

import { Alert, Button, Card, PageTitle, Table, Td } from "@/components/ui";
import { api, saveResponse } from "@/lib/api";

type Report = { ok: boolean; rows: number; errors: { row: number; error: string }[] };

export default function ImportPage() {
  const [file, setFile] = useState<File | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);

  const form = () => {
    const f = new FormData();
    f.append("file", file as File);
    return f;
  };

  const check = async () => {
    setError(null);
    setDone(null);
    try {
      const res = await api.upload("/members/import?dry_run=true", form());
      setReport(await res.json());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Check failed");
    }
  };

  const run = async () => {
    setError(null);
    try {
      const res = await api.upload("/members/import", form());
      const n = res.headers.get("X-Imported-Count");
      await saveResponse(res, "credentials.xlsx");
      setDone(`Imported ${n} members. The credentials sheet has downloaded — share each member's temporary password privately.`);
      setReport(null);
      setFile(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Import failed");
    }
  };

  return (
    <>
      <PageTitle title="Import members from Excel">
        <Button kind="secondary" onClick={() => api.download("/members/import/template", "members-template.xlsx")}>Download template</Button>
      </PageTitle>
      <Card>
        <ol className="mb-4 list-decimal space-y-1 pl-5 text-sm text-gray-600">
          <li>Download the template and fill one row per member (name, phone, plan, start date; paid amount optional).</li>
          <li>Plan names must match your plans exactly. Dates as DD-MM-YYYY.</li>
          <li>Check the file first. Nothing is saved unless every row is valid.</li>
        </ol>
        <input
          type="file"
          accept=".xlsx"
          onChange={(e) => {
            setFile(e.target.files?.[0] ?? null);
            setReport(null);
          }}
          className="mb-4 block"
        />
        <div className="flex gap-2">
          <Button kind="secondary" disabled={!file} onClick={check}>Check file</Button>
          <Button disabled={!file || !report?.ok} onClick={run}>Import</Button>
        </div>
        <Alert error={error} ok={done} />
        {report ? (
          report.ok ? (
            <Alert ok={`All ${report.rows} rows look good. Click Import.`} />
          ) : (
            <div className="mt-4">
              <p className="mb-2 font-semibold text-red-700">{report.errors.length} problem(s) — fix them in Excel and check again:</p>
              <Table head={["Row", "Problem"]}>
                {report.errors.map((e, i) => (
                  <tr key={i}>
                    <Td>{e.row || "—"}</Td>
                    <Td>{e.error}</Td>
                  </tr>
                ))}
              </Table>
            </div>
          )
        ) : null}
      </Card>
    </>
  );
}

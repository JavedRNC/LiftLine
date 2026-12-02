"use client";
import QRCode from "qrcode";
import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import { rupees } from "@/lib/format";
import type { UpiRequest } from "@/lib/types";

/** UPI QR with the amount filled in, for the member to scan at the desk. */
export function UpiQr({ membershipId, amountPaise }: { membershipId: number; amountPaise?: number }) {
  const [req, setReq] = useState<UpiRequest | null>(null);
  const [img, setImg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    const q = amountPaise ? `?amount_paise=${amountPaise}` : "";
    api
      .get<UpiRequest>(`/memberships/${membershipId}/upi${q}`)
      .then(async (r) => {
        const data = await QRCode.toDataURL(r.uri, { width: 240, margin: 1 });
        if (live) {
          setReq(r);
          setImg(data);
        }
      })
      .catch((e: Error) => live && setError(e.message));
    return () => {
      live = false;
    };
  }, [membershipId, amountPaise]);
  if (error) return <p className="text-sm text-red-700">{error}</p>;
  if (!req || !img) return <p className="text-sm text-gray-400">Making QR…</p>;
  return (
    <div className="mt-3 flex items-center gap-4 rounded-xl bg-gray-50 p-3">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={img} alt="UPI QR code" width={160} height={160} />
      <div className="text-sm">
        <div className="text-lg font-bold">{rupees(req.amount_paise)}</div>
        <div>to {req.upi_id}</div>
        <div className="mt-2 text-gray-500">Member scans with any UPI app. Record the payment as UPI once it arrives.</div>
      </div>
    </div>
  );
}

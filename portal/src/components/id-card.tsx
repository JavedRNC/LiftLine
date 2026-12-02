"use client";
import QRCode from "qrcode";
import { useEffect, useState } from "react";

import { niceDate } from "@/lib/format";
import type { Card } from "@/lib/types";

const initials = (n: string) =>
  n
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() ?? "")
    .join("");

/** One CR80 (85.6 × 54 mm) ID card. Used on screen and for printing. */
export function IdCard({ card }: { card: Card }) {
  const [qr, setQr] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    QRCode.toDataURL(card.qr, { margin: 0, width: 220, errorCorrectionLevel: "M" }).then((d) => live && setQr(d));
    return () => {
      live = false;
    };
  }, [card.qr]);
  const brand = card.branding.primary_color ?? "#e8590c";
  return (
    <div className="id-card flex flex-col overflow-hidden rounded-[3mm] border border-gray-300 bg-white" style={{ width: "85.6mm", height: "54mm" }}>
      <div className="flex items-center justify-between px-[3mm] py-[1.5mm] text-white" style={{ background: brand }}>
        <span className="truncate text-[10pt] font-black">{card.gym_name}</span>
        <span className="text-[8pt] font-bold">{card.member_no}</span>
      </div>
      <div className="flex flex-1 items-center gap-[3mm] px-[3mm]">
        <div className="flex min-w-0 flex-1 flex-col gap-[1mm]">
          {card.photo_url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={card.photo_url} alt="" className="h-[14mm] w-[14mm] rounded-full object-cover" />
          ) : (
            <div className="flex h-[14mm] w-[14mm] items-center justify-center rounded-full bg-orange-50 text-[12pt] font-black" style={{ color: brand }}>
              {initials(card.name)}
            </div>
          )}
          <div className="truncate text-[11pt] font-extrabold leading-tight">{card.name}</div>
          <div className="text-[7pt] text-gray-600">{card.phone}</div>
          <div className="text-[7pt] text-gray-600">
            {card.plan_name ?? ""} {card.valid_till ? `· till ${niceDate(card.valid_till)}` : ""}
          </div>
        </div>
        <div className="flex flex-col items-center">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          {qr ? <img src={qr} alt="Member QR" className="h-[26mm] w-[26mm]" /> : <div className="h-[26mm] w-[26mm]" />}
          <span className="mt-[0.5mm] text-[5.5pt] text-gray-500">Scan at the desk</span>
        </div>
      </div>
      <div className="px-[3mm] pb-[1mm] text-[5.5pt] text-gray-400">
        {card.gym_phone ? `${card.gym_phone} · ` : ""}If found, please return to {card.gym_name}
      </div>
    </div>
  );
}

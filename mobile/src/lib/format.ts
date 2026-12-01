export function rupees(paise: number): string {
  const r = Math.floor(paise / 100);
  const p = paise % 100;
  // Indian grouping: 1,23,45,678
  const s = r.toString();
  const last3 = s.slice(-3);
  const rest = s.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ',');
  return `₹${rest ? rest + ',' : ''}${last3}${p ? '.' + String(p).padStart(2, '0') : ''}`;
}

export function toPaise(rupeesText: string): number | null {
  const n = Number(rupeesText.replace(/[₹,\s]/g, ''));
  if (!Number.isFinite(n) || n < 0) return null;
  return Math.round(n * 100);
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** "2026-12-01" -> "1 Dec 2026" (date-only strings are not shifted by timezone). */
export function niceDate(iso: string | null | undefined): string {
  if (!iso) return '-';
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
  return `${d} ${MONTHS[m - 1]} ${y}`;
}

export function niceDateTime(iso: string): string {
  const dt = new Date(iso);
  const hh = dt.getHours();
  const mm = String(dt.getMinutes()).padStart(2, '0');
  const ampm = hh >= 12 ? 'PM' : 'AM';
  return `${dt.getDate()} ${MONTHS[dt.getMonth()]}, ${((hh + 11) % 12) + 1}:${mm} ${ampm}`;
}

export function todayISO(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

export function daysLeft(endISO: string): number {
  const [y, m, d] = endISO.split('-').map(Number);
  const end = new Date(y, m - 1, d);
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  return Math.round((end.getTime() - today.getTime()) / 86400000);
}

/** QR payload a member shows at the desk. The desk app parses it back. */
export function memberQr(gymCode: string, memberId: number): string {
  return `liftline:member:${gymCode}:${memberId}`;
}

export function parseMemberQr(data: string): { gym: string; memberId: number } | null {
  const m = /^liftline:member:([a-z0-9-]+):(\d+)$/.exec(data.trim());
  return m ? { gym: m[1], memberId: Number(m[2]) } : null;
}

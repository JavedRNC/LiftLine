import type { Metadata } from "next";

import { AuthProvider } from "@/lib/auth";
import { ThemeSync } from "@/lib/theme";
import "./globals.css";

export const metadata: Metadata = {
  title: "LiftLine — Gym admin",
  description: "Run your gym: members, payments, renewals and reminders.",
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="h-full antialiased" data-theme="blaze" suppressHydrationWarning>
      <body className="min-h-full">
        <AuthProvider>
          <ThemeSync />
          {children}
        </AuthProvider>
      </body>
    </html>
  );
}

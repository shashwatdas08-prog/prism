"use client";

import "./globals.css";
import { Inter } from "next/font";

const inter = Inter({ weight: ["400", "500", "600", "700"] });

export const metadata = {
  title: "PRISM - Financial Forensics & Tax Leakage",
  description: "Deterministic Financial Forensic & Tax Leakage Graph Engine",
};

// Suppress Next.js hydration warnings on <html> and <body>
export const dynamic = "force-dynamic";

// Default application root - Dashboard will be rendered by Next.js
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${inter.variable} antialiased min-h-screen bg-background bg-white`}
    >
      <body className="min-h-screen font-inter antialiased bg-background text-foreground">
        {children}
      </body>
    </html>
  );
}
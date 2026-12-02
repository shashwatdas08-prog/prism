import "./globals.css";
import { Inter } from "next/font/google";

const inter = Inter({ subsets: ["latin"] });

export const metadata = {
  title: "PRISM - Financial Forensics & Tax Leakage",
  description: "Deterministic Financial Forensic & Tax Leakage Graph Engine",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${inter.className} antialiased min-h-screen bg-background bg-white`}>
        {children}
      </body>
    </html>
  );
}
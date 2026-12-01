import type { Metadata } from "next";
import { Suspense } from "react";
import "./globals.css";
import StudioShell from "@/components/StudioShell";

export const metadata: Metadata = {
  title: "Clipping Studio — AI Clipping & Multi-Platform Publishing",
  description: "Standalone AI video clipping and multi-account social publishing studio",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="bg-[#090909] text-[#F5F5F5] antialiased">
        <Suspense fallback={<div className="min-h-screen bg-[#090909]" />}>
          <StudioShell>{children}</StudioShell>
        </Suspense>
      </body>
    </html>
  );
}

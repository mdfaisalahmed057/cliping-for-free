import type { Metadata } from "next";
import { Suspense } from "react";
import { Plus_Jakarta_Sans, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import StudioShell from "@/components/StudioShell";

const plusJakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Clipping Studio — AI Video Clipping & Multi-Platform Publishing",
  description:
    "Turn long-form videos, live streams, and large uploads into captioned 9:16 vertical clips and publish across YouTube, Instagram, and X — locally.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`dark ${plusJakarta.variable} ${jetbrainsMono.variable}`}
    >
      <body className="bg-[#090909] text-[#F5F5F7] antialiased selection:bg-violet-500/30 selection:text-violet-100">
        <Suspense fallback={<div className="min-h-screen bg-[#090909]" />}>
          <StudioShell>{children}</StudioShell>
        </Suspense>
      </body>
    </html>
  );
}

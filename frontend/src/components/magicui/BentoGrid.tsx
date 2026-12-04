import React from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";

interface BentoGridProps {
  children: React.ReactNode;
  className?: string;
}

export function BentoGrid({ children, className = "" }: BentoGridProps) {
  return (
    <div
      className={`grid w-full auto-rows-[20rem] grid-cols-1 md:grid-cols-3 gap-4 ${className}`}
    >
      {children}
    </div>
  );
}

interface BentoCardProps {
  name: string;
  className?: string;
  background?: React.ReactNode;
  Icon: React.ComponentType<{ className?: string }>;
  description: string;
  href: string;
  cta: string;
  badge?: string;
}

export function BentoCard({
  name,
  className = "",
  background,
  Icon,
  description,
  href,
  cta,
  badge,
}: BentoCardProps) {
  return (
    <div
      className={`group relative col-span-1 flex flex-col justify-between overflow-hidden rounded-2xl bg-[#111113] border border-white/[0.08] hover:border-white/[0.16] transition-all duration-300 ${className}`}
    >
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        {background}
        <div className="absolute inset-0 bg-gradient-to-t from-[#111113] via-[#111113]/65 to-transparent" />
      </div>

      <div className="relative z-10 flex items-center justify-between p-6 pb-0">
        <div className="w-10 h-10 rounded-xl bg-white/[0.04] border border-white/[0.08] flex items-center justify-center text-emerald-400 group-hover:scale-105 group-hover:border-emerald-500/40 transition-transform duration-300">
          <Icon className="w-5 h-5" />
        </div>
        {badge && (
          <span className="px-2.5 py-1 rounded-full text-[11px] font-mono font-medium bg-emerald-500/10 text-emerald-300 border border-emerald-500/25">
            {badge}
          </span>
        )}
      </div>

      <div className="relative z-10 flex flex-col gap-1.5 p-6 pt-0 transition-transform duration-300 group-hover:-translate-y-1">
        <h3 className="text-lg font-semibold tracking-tight text-[#F5F5F7]">
          {name}
        </h3>
        <p className="text-sm text-[#9AA39E] leading-relaxed max-w-md">
          {description}
        </p>
        <div className="pt-2">
          <Link
            href={href}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-300 hover:text-emerald-200 transition"
          >
            {cta}
            <ArrowRight className="w-3.5 h-3.5 transition-transform group-hover:translate-x-0.5" />
          </Link>
        </div>
      </div>
    </div>
  );
}

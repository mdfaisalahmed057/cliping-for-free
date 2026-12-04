import React from "react";
import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  Cpu,
  Film,
  HardDrive,
  Lock,
  Radio,
  Scissors,
  Send,
  Sliders,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import { BentoCard, BentoGrid } from "@/components/magicui/BentoGrid";
import { BorderBeam } from "@/components/magicui/BorderBeam";
import { HeroVideoDialog } from "@/components/magicui/HeroVideoDialog";
import { Marquee } from "@/components/magicui/Marquee";
import { InstagramIcon, XIcon, YouTubeIcon } from "@/components/BrandIcons";

const TESTIMONIALS_ROW_1 = [
  {
    name: "Marcus Vance",
    role: "Podcast Producer · 420K Subs",
    quote:
      "We feed 2-hour 4K recordings straight into Clipping Studio on our workstation. No 20-minute cloud upload wait, and the YuNet 9:16 tracking nails speaker switches.",
    metric: "14 clips / episode",
  },
  {
    name: "Elena Rostova",
    role: "Creator & Tech Educator",
    quote:
      "Keeping OAuth tokens and raw footage local in storage/clipping.db is huge for our studio. Batch publishing to YouTube Shorts and X in one queue saves hours.",
    metric: "3 platforms synced",
  },
  {
    name: "Devon Brooks",
    role: "Live Stream Clipping Lead",
    quote:
      "Bounded live stream capture + ended VOD support means we can clip tournaments while they are still wrapping up and push highlights before anyone else.",
    metric: "< 4 min turnaround",
  },
  {
    name: "Sora Takahashi",
    role: "Short-Form Agency Editor",
    quote:
      "The word-level burned-in captions and -14 LUFS audio mixing in the Clip Editor replace three separate tools in our daily workflow.",
    metric: "Zero cloud fees",
  },
];

const TESTIMONIALS_ROW_2 = [
  {
    name: "Liam O'Connor",
    role: "Founder & Video Essayist",
    quote:
      "PydanticAI virality scoring surfaces hooks I completely missed in a 90-minute interview. The transcript-first workflow feels like magic.",
    metric: "96% hook accuracy",
  },
  {
    name: "Priya Nair",
    role: "Social Growth Strategist",
    quote:
      "Managing 6 brand channels across YouTube, Instagram, and X with independent per-destination job tracking and automatic retries is rock solid.",
    metric: "6 accounts managed",
  },
  {
    name: "Noah Lindqvist",
    role: "Documentary Filmmaker",
    quote:
      "Chunked 15+ GB uploads handle ProRes and high-bitrate camera masters without choking the browser. Finally a clipping tool built for real files.",
    metric: "15+ GB uploads",
  },
  {
    name: "Camila Reyes",
    role: "Gaming & Esports Producer",
    quote:
      "The dark studio UI stays out of the way. Drop a URL, review the scored clips, tweak SFX in the editor, and schedule the whole week.",
    metric: "Weekly batching",
  },
];

function TestimonialCard({
  name,
  role,
  quote,
  metric,
}: {
  name: string;
  role: string;
  quote: string;
  metric: string;
}) {
  return (
    <figure className="w-[340px] sm:w-[370px] shrink-0 rounded-2xl bg-[#111113] border border-white/[0.08] p-5 flex flex-col justify-between gap-4 hover:border-white/[0.15] transition">
      <blockquote className="text-sm text-[#D4D4D8] leading-relaxed">
        &ldquo;{quote}&rdquo;
      </blockquote>
      <figcaption className="flex items-center justify-between gap-3 pt-3 border-t border-white/[0.06]">
        <div className="min-w-0">
          <div className="text-xs font-semibold text-[#F5F5F7] truncate">{name}</div>
          <div className="text-[11px] text-[#9A9AA2] truncate">{role}</div>
        </div>
        <span className="px-2.5 py-1 rounded-full bg-white/[0.04] border border-white/[0.08] text-[10px] font-mono text-violet-300 shrink-0">
          {metric}
        </span>
      </figcaption>
    </figure>
  );
}

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[#090909] text-[#F5F5F7] relative overflow-x-hidden">
      {/* Top Glowing Show Curve + Subtle Grid */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-0 h-[520px] overflow-hidden"
      >
        <div
          className="absolute inset-0 opacity-25"
          style={{
            backgroundImage:
              "linear-gradient(to right, rgba(255,255,255,0.04) 1px, transparent 1px), linear-gradient(to bottom, rgba(255,255,255,0.04) 1px, transparent 1px)",
            backgroundSize: "48px 48px",
            maskImage:
              "radial-gradient(ellipse 65% 55% at 50% 0%, #000 60%, transparent 100%)",
            WebkitMaskImage:
              "radial-gradient(ellipse 65% 55% at 50% 0%, #000 60%, transparent 100%)",
          }}
        />
        <div
          className="absolute -top-44 left-1/2 -translate-x-1/2 w-[920px] h-[360px] rounded-full opacity-55 blur-[110px]"
          style={{
            background:
              "radial-gradient(circle, rgba(139,92,246,0.35) 0%, rgba(56,189,248,0.12) 45%, transparent 75%)",
          }}
        />
        {/* Sweeping Top Show Curve */}
        <svg
          viewBox="0 0 1024 280"
          fill="none"
          className="absolute left-1/2 top-0 -translate-x-1/2 w-full max-w-5xl [mask-image:linear-gradient(to_bottom,white_20%,transparent_95%)]"
        >
          <path
            d="M0 260 C 256 40, 768 40, 1024 260"
            stroke="url(#hero-curve-grad)"
            strokeWidth="1.75"
          />
          <defs>
            <linearGradient id="hero-curve-grad" x1="0" y1="0" x2="1024" y2="0" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="rgba(139,92,246,0)" />
              <stop offset="50%" stopColor="rgba(167,139,250,0.7)" />
              <stop offset="100%" stopColor="rgba(56,189,248,0)" />
            </linearGradient>
          </defs>
        </svg>
      </div>

      {/* Centered Floating Glass Navbar with Top Fade */}
      <header className="fixed top-0 inset-x-0 z-40 pointer-events-none bg-gradient-to-b from-[#090909] via-[#090909]/80 to-transparent pt-4 pb-6 px-4">
        <nav className="pointer-events-auto max-w-3xl mx-auto h-13 px-4 sm:px-5 rounded-full bg-[#111114]/80 border border-white/[0.1] backdrop-blur-xl shadow-[0_10px_40px_-10px_rgba(0,0,0,0.85)] flex items-center justify-between gap-4">
          <Link href="/" className="flex items-center gap-2 group shrink-0">
            <div className="w-7 h-7 rounded-full bg-violet-600/20 border border-violet-500/35 flex items-center justify-center text-violet-300 group-hover:bg-violet-600 group-hover:text-white transition">
              <Sparkles className="w-3.5 h-3.5" />
            </div>
            <span className="text-xs sm:text-sm font-semibold tracking-tight text-[#F5F5F7]">
              Clipping Studio
            </span>
          </Link>

          <div className="hidden md:flex items-center gap-6 text-xs font-medium text-[#9A9AA2]">
            <a href="#demo" className="hover:text-[#F5F5F7] transition">
              Product Reel
            </a>
            <a href="#workflow" className="hover:text-[#F5F5F7] transition">
              Workflow
            </a>
            <a href="#features" className="hover:text-[#F5F5F7] transition">
              Capabilities
            </a>
            <a href="#testimonials" className="hover:text-[#F5F5F7] transition">
              Testimonials
            </a>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <Link
              href="/dashboard"
              className="px-3 py-1.5 rounded-full text-xs font-medium text-[#D4D4D8] hover:text-white hover:bg-white/[0.06] transition"
            >
              Dashboard
            </Link>
            <Link
              href="/create"
              className="px-3.5 py-1.5 rounded-full bg-violet-600 hover:bg-violet-500 text-xs font-semibold text-white flex items-center gap-1.5 shadow-md shadow-violet-600/25 transition"
            >
              Create Clips
              <ArrowRight className="w-3 h-3" />
            </Link>
          </div>
        </nav>
      </header>

      <main className="relative z-10">
        {/* 1. HERO SECTION */}
        <section className="max-w-6xl mx-auto px-5 sm:px-8 pt-28 sm:pt-36 pb-12 text-center">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#141417] border border-white/[0.1] text-xs font-medium text-[#D4D4D8] mb-7">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            <span>Local-First AI Video Pipeline</span>
            <span className="text-white/20">|</span>
            <span className="font-mono text-[11px] text-violet-300">v1.0 Studio</span>
          </div>

          <h1 className="text-4xl sm:text-6xl font-semibold tracking-[-0.035em] text-[#F5F5F7] max-w-4xl mx-auto leading-[1.06]">
            Turn long-form video into{" "}
            <span className="text-transparent bg-clip-text bg-gradient-to-b from-white to-violet-300">
              viral vertical clips
            </span>{" "}
            — locally.
          </h1>

          <p className="mt-5 text-base sm:text-lg text-[#9A9AA2] max-w-2xl mx-auto leading-relaxed">
            Ingest URLs, live streams, or 15+ GB uploads. Score peak hooks with AI,
            auto-reframe to 9:16 with burned-in word captions, and batch publish to
            YouTube, Instagram, and X from your own machine.
          </p>

          <div className="mt-8 flex flex-col sm:flex-row items-center justify-center gap-3.5">
            <Link
              href="/create"
              className="w-full sm:w-auto px-6 py-3 rounded-xl bg-violet-600 hover:bg-violet-500 text-sm font-semibold text-white flex items-center justify-center gap-2 shadow-xl shadow-violet-600/25 transition"
            >
              Start Clipping Free
              <ArrowRight className="w-4 h-4" />
            </Link>
            <a
              href="#demo"
              className="w-full sm:w-auto px-6 py-3 rounded-xl bg-[#141417] hover:bg-[#1C1C20] border border-white/[0.1] hover:border-white/[0.18] text-sm font-medium text-[#F5F5F7] flex items-center justify-center gap-2 transition"
            >
              Watch Studio Reel
            </a>
          </div>

          {/* Hero Visual Preview Frame with Fade */}
          <div className="mt-12 relative max-w-5xl mx-auto rounded-2xl p-1.5 bg-gradient-to-b from-white/[0.14] via-white/[0.04] to-transparent border border-white/[0.08] shadow-2xl">
            <div className="relative rounded-xl overflow-hidden bg-[#0C0C0E] aspect-[16/9]">
              <img
                src="/hero-studio.jpg"
                alt="Clipping Studio waveform timeline and 9:16 vertical clip preview"
                className="w-full h-full object-cover opacity-90"
              />
              <div
                aria-hidden="true"
                className="pointer-events-none absolute inset-x-0 bottom-0 h-28 bg-gradient-to-t from-[#090909] via-[#090909]/70 to-transparent"
              />
              <a
                href="#demo"
                className="absolute bottom-5 left-1/2 -translate-x-1/2 px-4 py-2 rounded-full bg-[#141417]/90 hover:bg-[#1E1E24] border border-white/[0.14] text-xs font-medium text-[#F5F5F7] backdrop-blur-md flex items-center gap-2 transition shadow-lg"
              >
                <span className="w-2 h-2 rounded-full bg-violet-400 animate-pulse" />
                Explore Interactive Studio Reel
              </a>
            </div>
          </div>

          {/* Trust & Spec Strip */}
          <div className="mt-12 grid grid-cols-2 sm:grid-cols-4 gap-3 max-w-3xl mx-auto pt-8 border-t border-white/[0.07]">
            {[
              { label: "Chunked Uploads", value: "15+ GB" },
              { label: "Face Reframing", value: "9:16 YuNet" },
              { label: "Multi-Account", value: "YT · IG · X" },
              { label: "Storage & OAuth", value: "100% Local" },
            ].map((stat) => (
              <div key={stat.label} className="text-center">
                <div className="text-sm sm:text-base font-semibold font-mono text-[#F5F5F7]">
                  {stat.value}
                </div>
                <div className="text-[11px] text-[#9A9AA2] mt-0.5">{stat.label}</div>
              </div>
            ))}
          </div>
        </section>

        {/* 2. MAIN VIDEO SECTION (Magic UI HeroVideoDialog + BorderBeam) */}
        <section id="demo" className="max-w-6xl mx-auto px-5 sm:px-8 pb-24">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-5">
            <div>
              <div className="text-[11px] font-mono uppercase tracking-widest text-violet-400">
                Interactive Studio Reel
              </div>
              <h2 className="text-xl sm:text-2xl font-semibold tracking-tight text-[#F5F5F7] mt-1">
                From raw timeline to multi-platform publish in four stages
              </h2>
            </div>
            <p className="text-xs text-[#9A9AA2] max-w-xs">
              Click any stage below to inspect how the local FFmpeg + AI pipeline
              processes your footage.
            </p>
          </div>

          <HeroVideoDialog />
        </section>

        {/* 3. WORKFLOW ARCHITECTURE STRIP */}
        <section
          id="workflow"
          className="border-y border-white/[0.07] bg-[#0C0C0E] py-20"
        >
          <div className="max-w-6xl mx-auto px-5 sm:px-8">
            <div className="max-w-2xl mb-12">
              <div className="text-[11px] font-mono uppercase tracking-widest text-violet-400">
                End-to-End Pipeline
              </div>
              <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-[#F5F5F7] mt-2">
                Built for speed, zero cloud bottlenecks
              </h2>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {[
                {
                  step: "01",
                  title: "Ingest Any Source",
                  desc: "Paste a YouTube URL (yt-dlp), capture a live stream, or upload 15+ GB local files in 10 MB chunks.",
                  icon: UploadCloud,
                },
                {
                  step: "02",
                  title: "Transcribe & Score",
                  desc: "AssemblyAI or Whisper extracts word timestamps while PydanticAI ranks high-retention viral hooks.",
                  icon: Cpu,
                },
                {
                  step: "03",
                  title: "Reframe & Style",
                  desc: "OpenCV YuNet locks onto speakers in 9:16 with burned-in animated captions, filters, SFX & music.",
                  icon: Scissors,
                },
                {
                  step: "04",
                  title: "Batch Publish",
                  desc: "Schedule or ship immediately across multiple YouTube, Instagram, and X accounts with retry tracking.",
                  icon: Send,
                },
              ].map((item, idx) => {
                const Icon = item.icon;
                return (
                  <div
                    key={item.step}
                    className="relative rounded-2xl bg-[#111113] border border-white/[0.08] p-6 flex flex-col justify-between gap-6"
                  >
                    {idx === 1 && <BorderBeam size={160} duration={14} delay={2} />}
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-mono text-violet-300 bg-violet-500/10 border border-violet-500/20 px-2.5 py-1 rounded-lg">
                        {item.step}
                      </span>
                      <Icon className="w-4 h-4 text-[#9A9AA2]" />
                    </div>
                    <div>
                      <h3 className="text-base font-semibold text-[#F5F5F7]">
                        {item.title}
                      </h3>
                      <p className="text-xs text-[#9A9AA2] leading-relaxed mt-2">
                        {item.desc}
                      </p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* 4. CAPABILITIES BENTO GRID (Magic UI BentoGrid) */}
        <section id="features" className="max-w-6xl mx-auto px-5 sm:px-8 py-24">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-10">
            <div>
              <div className="text-[11px] font-mono uppercase tracking-widest text-violet-400">
                Studio Capabilities
              </div>
              <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-[#F5F5F7] mt-2">
                Every tool from raw ingest to final post
              </h2>
            </div>
            <Link
              href="/dashboard"
              className="text-xs font-medium text-violet-300 hover:text-violet-200 inline-flex items-center gap-1.5"
            >
              Explore Studio Dashboard
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          <BentoGrid>
            {/* Card 1: Multi-Source Ingest (2 cols) */}
            <BentoCard
              name="Multi-Source Ingest & Live Capture"
              description="Drop a video URL, capture bounded live streams or ended VODs, or stream 15+ GB local masters via 10 MB chunked uploads."
              Icon={Radio}
              href="/create"
              cta="Open Ingest Studio"
              badge="yt-dlp · 15+ GB"
              className="md:col-span-2"
              background={
                <div className="p-6 pt-16 grid grid-cols-3 gap-3 opacity-55">
                  {[
                    { tag: "URL", title: "youtube.com/watch?v=...", status: "READY" },
                    { tag: "LIVE", title: "Stream Capture (45m)", status: "BOUNDED" },
                    { tag: "FILE", title: "podcast_4k_master.mov", status: "14.2 GB" },
                  ].map((src) => (
                    <div
                      key={src.tag}
                      className="rounded-xl bg-[#18181C] border border-white/[0.08] p-3 space-y-2"
                    >
                      <span className="text-[10px] font-mono text-violet-300 bg-violet-500/15 px-2 py-0.5 rounded">
                        {src.tag}
                      </span>
                      <div className="text-xs font-mono text-[#D4D4D8] truncate">
                        {src.title}
                      </div>
                      <div className="text-[10px] font-mono text-emerald-400">
                        {src.status}
                      </div>
                    </div>
                  ))}
                </div>
              }
            />

            {/* Card 2: AI Virality Scoring (1 col) */}
            <BentoCard
              name="AI Virality & Transcripts"
              description="AssemblyAI and Whisper word-level transcription paired with PydanticAI virality scoring."
              Icon={Sparkles}
              href="/clips"
              cta="Browse Clip Library"
              badge="PydanticAI"
              className="md:col-span-1"
              background={
                <div className="p-6 pt-16 space-y-2.5 opacity-60">
                  {[
                    { label: "Hook #1 · 04:12", score: "96" },
                    { label: "Hook #2 · 18:40", score: "91" },
                    { label: "Hook #3 · 31:05", score: "87" },
                  ].map((h) => (
                    <div
                      key={h.label}
                      className="flex items-center justify-between px-3 py-2 rounded-lg bg-[#18181C] border border-white/[0.08]"
                    >
                      <span className="text-[11px] font-mono text-[#D4D4D8]">
                        {h.label}
                      </span>
                      <span className="text-[11px] font-mono font-semibold text-emerald-300">
                        {h.score}/100
                      </span>
                    </div>
                  ))}
                </div>
              }
            />

            {/* Card 3: Clip Editor & Reframing (1 col) */}
            <BentoCard
              name="9:16 Reframe & Clip Editor"
              description="YuNet face-tracked vertical framing, color filters, SFX, music beds, and animated word subtitles."
              Icon={Sliders}
              href="/editor"
              cta="Launch Clip Editor"
              badge="OpenCV YuNet"
              className="md:col-span-1"
              background={
                <div className="p-6 pt-16 flex items-center justify-center opacity-55">
                  <div className="w-28 h-28 rounded-xl border border-dashed border-violet-400/50 bg-violet-500/10 flex flex-col items-center justify-center gap-1.5">
                    <Film className="w-5 h-5 text-violet-300" />
                    <span className="text-[10px] font-mono text-violet-200">
                      1080 × 1920
                    </span>
                  </div>
                </div>
              }
            />

            {/* Card 4: Multi-Account Publishing (2 cols) */}
            <BentoCard
              name="Multi-Account Social Publishing Engine"
              description="Connect multiple YouTube, Instagram, and X accounts with encrypted OAuth at rest, scheduled queues, and independent retry tracking."
              Icon={Send}
              href="/publish"
              cta="Open Publishing Studio"
              badge="Encrypted OAuth"
              className="md:col-span-2"
              background={
                <div className="p-6 pt-16 grid grid-cols-3 gap-3 opacity-60">
                  {[
                    {
                      name: "YouTube Shorts",
                      state: "PUBLISHED",
                      icon: <YouTubeIcon className="w-4 h-4 text-red-400" />,
                    },
                    {
                      name: "Instagram Reels",
                      state: "UPLOADING",
                      icon: <InstagramIcon className="w-4 h-4 text-pink-400" />,
                    },
                    {
                      name: "X (Twitter)",
                      state: "SCHEDULED",
                      icon: <XIcon className="w-4 h-4 text-zinc-200" />,
                    },
                  ].map((p) => (
                    <div
                      key={p.name}
                      className="rounded-xl bg-[#18181C] border border-white/[0.08] p-3 flex flex-col gap-2"
                    >
                      <div className="flex items-center justify-between">
                        {p.icon}
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                      </div>
                      <div className="text-xs font-medium text-[#F5F5F7] truncate">
                        {p.name}
                      </div>
                      <div className="text-[10px] font-mono text-[#9A9AA2]">
                        {p.state}
                      </div>
                    </div>
                  ))}
                </div>
              }
            />
          </BentoGrid>
        </section>

        {/* 5. TESTIMONIALS SECTION (Magic UI Marquee) */}
        <section
          id="testimonials"
          className="border-t border-white/[0.07] bg-[#0C0C0E] py-24 overflow-hidden"
        >
          <div className="max-w-6xl mx-auto px-5 sm:px-8 mb-12 text-center">
            <div className="text-[11px] font-mono uppercase tracking-widest text-violet-400">
              Creator & Studio Proof
            </div>
            <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-[#F5F5F7] mt-2">
              Trusted by creators who own their pipeline
            </h2>
            <p className="text-sm text-[#9A9AA2] mt-2 max-w-xl mx-auto">
              Built for podcasters, live streamers, and editing teams who want
              studio-grade automation without surrendering their media to the cloud.
            </p>
          </div>

          <div className="relative flex flex-col gap-4">
            <Marquee pauseOnHover className="[--duration:42s]">
              {TESTIMONIALS_ROW_1.map((t) => (
                <TestimonialCard key={t.name} {...t} />
              ))}
            </Marquee>
            <Marquee reverse pauseOnHover className="[--duration:46s]">
              {TESTIMONIALS_ROW_2.map((t) => (
                <TestimonialCard key={t.name} {...t} />
              ))}
            </Marquee>

            {/* Left & Right Edge Fade Masks */}
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-y-0 left-0 w-20 sm:w-36 bg-gradient-to-r from-[#0C0C0E] to-transparent z-10"
            />
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-y-0 right-0 w-20 sm:w-36 bg-gradient-to-l from-[#0C0C0E] to-transparent z-10"
            />
          </div>
        </section>

        {/* 6. LOCAL-FIRST ARCHITECTURE & FINAL CTA */}
        <section className="max-w-6xl mx-auto px-5 sm:px-8 py-24">
          <div className="relative rounded-3xl bg-[#111113] border border-white/[0.1] p-8 sm:p-12 overflow-hidden">
            <BorderBeam size={260} duration={14} borderWidth={1.5} />

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
              <div className="lg:col-span-7 space-y-4">
                <div className="inline-flex items-center gap-2 text-xs font-mono text-emerald-300 bg-emerald-500/10 border border-emerald-500/25 px-3 py-1 rounded-full">
                  <Lock className="w-3.5 h-3.5" />
                  Local-First Security & Storage
                </div>
                <h2 className="text-2xl sm:text-4xl font-semibold tracking-tight text-[#F5F5F7]">
                  Your footage, your OAuth keys, your hardware.
                </h2>
                <p className="text-sm sm:text-base text-[#9A9AA2] leading-relaxed max-w-xl">
                  Clipping Studio binds to <code className="text-violet-300">127.0.0.1</code> by
                  default, stores projects in <code className="text-violet-300">storage/clipping.db</code>,
                  and encrypts every social OAuth token at rest.
                </p>
                <div className="pt-2 flex flex-wrap gap-3">
                  <Link
                    href="/create"
                    className="px-5 py-2.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-sm font-semibold text-white inline-flex items-center gap-2 shadow-lg shadow-violet-600/20 transition"
                  >
                    Create New Clips
                    <ArrowRight className="w-4 h-4" />
                  </Link>
                  <Link
                    href="/dashboard"
                    className="px-5 py-2.5 rounded-xl bg-[#1A1A1E] hover:bg-[#222228] border border-white/[0.1] text-sm font-medium text-[#F5F5F7] transition"
                  >
                    Open Studio Dashboard
                  </Link>
                </div>
              </div>

              <div className="lg:col-span-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-1 gap-3">
                {[
                  {
                    icon: HardDrive,
                    title: "Local SQLite + Media Store",
                    desc: "Zero external media buckets required.",
                  },
                  {
                    icon: Lock,
                    title: "Encrypted OAuth Tokens",
                    desc: "Automatic refresh for YouTube, IG & X.",
                  },
                  {
                    icon: Cpu,
                    title: "FFmpeg + OpenCV Pipeline",
                    desc: "Hardware-friendly local video rendering.",
                  },
                ].map((spec) => {
                  const SpecIcon = spec.icon;
                  return (
                    <div
                      key={spec.title}
                      className="p-4 rounded-2xl bg-[#161619] border border-white/[0.07] flex items-start gap-3"
                    >
                      <SpecIcon className="w-4 h-4 text-violet-400 mt-0.5 shrink-0" />
                      <div>
                        <div className="text-xs font-semibold text-[#F5F5F7]">
                          {spec.title}
                        </div>
                        <div className="text-xs text-[#9A9AA2] mt-0.5">{spec.desc}</div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* 7. FOOTER */}
      <footer className="border-t border-white/[0.07] bg-[#090909]">
        <div className="max-w-6xl mx-auto px-5 sm:px-8 py-10 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-6">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-lg bg-violet-600/20 border border-violet-500/30 flex items-center justify-center text-violet-400">
              <Sparkles className="w-3.5 h-3.5" />
            </div>
            <div>
              <div className="text-xs font-semibold text-[#F5F5F7]">Clipping Studio</div>
              <div className="text-[11px] text-[#71717A]">
                Local-first AI clipping & multi-platform publishing
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-5 text-xs text-[#9A9AA2]">
            <Link href="/dashboard" className="hover:text-white transition">
              Dashboard
            </Link>
            <Link href="/create" className="hover:text-white transition">
              Create Clips
            </Link>
            <Link href="/clips" className="hover:text-white transition">
              Clip Library
            </Link>
            <Link href="/editor" className="hover:text-white transition">
              Editor
            </Link>
            <Link href="/publish" className="hover:text-white transition">
              Publish
            </Link>
            <Link href="/accounts" className="hover:text-white transition">
              Accounts
            </Link>
            <Link href="/settings" className="hover:text-white transition">
              Settings
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}

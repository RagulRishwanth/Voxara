import React from "react";
import Link from "next/link";

/** Standard card: 20px radius, border, soft shadow, 20–22px padding. */
export function Card({
  children,
  className = "",
  padded = true,
  as: Tag = "section",
}: {
  children: React.ReactNode;
  className?: string;
  padded?: boolean;
  as?: React.ElementType;
}) {
  return <Tag className={`vx-card ${padded ? "p-5 sm:p-[22px]" : ""} ${className}`}>{children}</Tag>;
}

/** Small uppercase tinted pill label (e.g. RECORD → TRANSCRIBE → ANALYSE). */
export function Eyebrow({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full bg-tint px-3 py-1.5 text-[11px] font-semibold uppercase tracking-[0.07em] text-accent ${className}`}
    >
      {children}
    </span>
  );
}

type PillTone = "blue" | "amber" | "green" | "neutral";

const PILL_TONES: Record<PillTone, string> = {
  blue: "bg-tint text-accent",
  amber: "bg-vx-amber-soft text-vx-amber",
  green: "bg-vx-green-soft text-vx-green",
  neutral: "bg-surface text-muted border border-line",
};

/** Status pill: Pending (amber), Done (green), meeting numbers (blue), neutral. */
export function Pill({
  tone = "blue",
  children,
  className = "",
}: {
  tone?: PillTone;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-semibold ${PILL_TONES[tone]} ${className}`}
    >
      {children}
    </span>
  );
}

type ButtonProps = {
  children: React.ReactNode;
  variant?: "primary" | "secondary";
  className?: string;
  href?: string;
} & Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, "className">;

/** Primary: 135° gradient + glow, 16px radius. Secondary: surface + border. */
export function Button({ children, variant = "primary", className = "", href, ...rest }: ButtonProps) {
  const base =
    "inline-flex items-center justify-center gap-2.5 rounded-2xl px-6 py-3.5 text-[15px] font-semibold transition active:scale-[0.98] disabled:opacity-50";
  const tone =
    variant === "primary"
      ? "btn-brand rounded-[16px]"
      : "bg-surface border border-line text-ink hover:border-accent-2";
  if (href) {
    return (
      <Link href={href} className={`${base} ${tone} ${className}`}>
        {children}
      </Link>
    );
  }
  return (
    <button {...rest} className={`${base} ${tone} ${className}`}>
      {children}
    </button>
  );
}

/** Text input: 44px, 12px radius, surface background, blue focus ring. */
export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  function Input({ className = "", ...props }, ref) {
    return <input ref={ref} {...props} className={`vx-input ${className}`} />;
  }
);

/** Tinted icon container (stat chips etc.). */
export function IconChip({
  children,
  tone = "blue",
  className = "",
}: {
  children: React.ReactNode;
  tone?: Exclude<PillTone, "neutral">;
  className?: string;
}) {
  return (
    <span
      className={`inline-grid h-9 w-9 shrink-0 place-items-center rounded-xl ${PILL_TONES[tone]} ${className}`}
    >
      {children}
    </span>
  );
}

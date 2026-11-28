import React from "react";

/** Voxara brand mark using the official logo asset (/voxara-logo.png). */
export function LogoMark({ size = 40, className = "" }: { size?: number; className?: string }) {
  return (
    <span
      className={`inline-flex shrink-0 items-center justify-center ${className}`}
      style={{
        width: size,
        height: size,
      }}
    >
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src="/voxara-logo.png"
        alt="Voxara"
        width={size}
        height={size}
        className="h-full w-full object-contain"
        decoding="async"
      />
    </span>
  );
}

/** Mark + wordmark + tagline lockup. */
export function Logo({
  size = 40,
  showTagline = true,
  className = "",
}: {
  size?: number;
  showTagline?: boolean;
  className?: string;
}) {
  return (
    <span className={`flex items-center gap-3 min-w-0 ${className}`}>
      <LogoMark size={size} />
      <span className="min-w-0">
        <span className="block font-display text-[19px] font-bold leading-tight text-ink truncate">Voxara</span>
        {showTagline && (
          <span className="block text-[11px] font-medium text-muted truncate mt-0.5">
            Intelligence behind voice.
          </span>
        )}
      </span>
    </span>
  );
}

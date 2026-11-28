import React from "react";

interface WaveformProps {
  bars?: number;
  /** Peak bar height in px (animation ceiling). */
  maxHeight?: number;
  /** 0–1 live audio level. When provided, bars follow the level instead of the idle animation. */
  level?: number;
  className?: string;
}

/** Animated voice waveform: 4px bars, 4px gap, staggered 1.2s pulse. */
export function Waveform({ bars = 40, maxHeight = 34, level, className = "" }: WaveformProps) {
  const live = typeof level === "number";
  const clamped = live ? Math.max(0, Math.min(1, level as number)) : 0;

  return (
    <div
      aria-hidden="true"
      className={`flex items-center gap-1 ${className}`}
      style={{ height: maxHeight + 10, ["--vx-wave-max" as string]: `${maxHeight}px` }}
    >
      {Array.from({ length: bars }).map((_, i) => {
        const shape = 0.25 + ((i * 37) % 26) / 26 * 0.75; // deterministic, SSR-safe
        const liveHeight = 8 + clamped * (maxHeight - 8) * shape;
        return (
          <span
            key={i}
            className="vx-wave-bar"
            style={
              live
                ? { height: liveHeight, animation: "none", transition: "height 90ms linear" }
                : { height: 8 + ((i * 37) % 26), animationDelay: `${(i % 6) * 0.15}s` }
            }
          />
        );
      })}
    </div>
  );
}

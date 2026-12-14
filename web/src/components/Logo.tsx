import { cn } from "cn";

/** Argus Panoptes mark: an almond eye outline whose iris is a tiny node graph. */
export function EyeMark({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 32 20"
      className={cn("size-5", className)}
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <path
        d="M1 10C1 10 7 2 16 2C25 2 31 10 31 10C31 10 25 18 16 18C7 18 1 10 1 10Z"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
      <circle cx="16" cy="10" r="5.5" stroke="currentColor" strokeWidth="1.2" opacity="0.5" />
      <g stroke="currentColor" strokeWidth="1.1" opacity="0.9">
        <line x1="13" y1="8.5" x2="18.5" y2="7" />
        <line x1="18.5" y1="7" x2="19" y2="12.5" />
        <line x1="13" y1="8.5" x2="19" y2="12.5" />
      </g>
      <circle cx="13" cy="8.5" r="1.4" fill="currentColor" />
      <circle cx="18.5" cy="7" r="1.4" fill="currentColor" />
      <circle cx="19" cy="12.5" r="1.4" fill="currentColor" />
    </svg>
  );
}

export function Logo({ className }: { className?: string }) {
  return (
    <div className={cn("text-foreground flex items-center gap-2", className)}>
      <EyeMark className="text-brand" />
      <span className="font-sans text-base font-semibold tracking-tight">Argus</span>
    </div>
  );
}

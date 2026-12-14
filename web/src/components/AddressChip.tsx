"use client";

import { Check, Copy } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { categoryColorVar, cssVar } from "@/lib/colors";
import { shortenAddress } from "@/lib/format";
import { cn } from "cn";

interface AddressChipProps {
  address: string;
  label?: string | null;
  category?: string | null;
  link?: boolean;
  className?: string;
}

export function AddressChip({ address, label, category, link = true, className }: AddressChipProps) {
  const [copied, setCopied] = useState(false);

  async function handleCopy(e: React.MouseEvent) {
    e.preventDefault();
    e.stopPropagation();
    try {
      await navigator.clipboard.writeText(address);
      setCopied(true);
      setTimeout(() => setCopied(false), 1200);
    } catch {
      // clipboard unavailable — no-op
    }
  }

  const inner = (
    <span
      className={cn(
        "group border-border bg-surface-1 text-foreground hover:border-border-strong inline-flex items-center gap-1.5 rounded-md border px-1.5 py-0.5 font-mono text-xs transition-colors",
        className,
      )}
    >
      {category && (
        <span
          className="size-1.5 shrink-0 rounded-full"
          style={{ backgroundColor: cssVar(categoryColorVar(category)) }}
        />
      )}
      <span className="tabular-nums-all">{shortenAddress(address)}</span>
      {label && <span className="text-text-muted not-italic">· {label}</span>}
      <button
        type="button"
        onClick={handleCopy}
        className="text-text-faint hover:text-foreground opacity-0 transition-opacity group-hover:opacity-100"
        aria-label="Copy address"
      >
        {copied ? <Check className="size-3" /> : <Copy className="size-3" />}
      </button>
    </span>
  );

  const content = link ? (
    <Link href={`/address/${address}`} onClick={(e) => e.stopPropagation()}>
      {inner}
    </Link>
  ) : (
    inner
  );

  return (
    <Tooltip>
      <TooltipTrigger render={content} />
      <TooltipContent className="font-mono text-xs">{address}</TooltipContent>
    </Tooltip>
  );
}

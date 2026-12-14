"use client";

import { useQuery } from "@tanstack/react-query";
import { Activity, Info, LayoutDashboard, Search, Waves } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { Logo } from "@/components/Logo";
import { api } from "@/lib/api";
import { formatBlockNumber } from "@/lib/format";
import { cn } from "cn";

const NAV = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/address", label: "Investigate", icon: Search },
  { href: "/flows", label: "Flows", icon: Waves },
  { href: "/alerts", label: "Alerts", icon: Activity },
  { href: "/about", label: "About", icon: Info },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="border-border bg-surface-1 flex h-full w-[232px] shrink-0 flex-col border-r">
      <div className="border-border flex h-14 items-center border-b px-4">
        <Link href="/">
          <Logo />
        </Link>
      </div>
      <nav className="flex flex-1 flex-col gap-0.5 p-3">
        {NAV.map((item) => {
          const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                active
                  ? "bg-surface-2 text-foreground"
                  : "text-text-muted hover:bg-surface-2/60 hover:text-foreground",
              )}
            >
              <item.icon className="size-4" />
              {item.label}
            </Link>
          );
        })}
      </nav>
      <div className="border-border border-t p-3">
        <LiveIndicator />
      </div>
    </aside>
  );
}

function LiveIndicator() {
  const { data } = useQuery({
    queryKey: ["sidebar-stats"],
    queryFn: () => api.stats(),
    refetchInterval: 5000,
  });

  return (
    <div className="text-text-muted flex items-center gap-2 px-1 font-mono text-xs">
      <span className="relative flex size-2">
        <span
          className={cn(
            "absolute inline-flex h-full w-full animate-ping rounded-full opacity-60",
            data ? "bg-ok" : "bg-text-faint",
          )}
        />
        <span className={cn("relative inline-flex size-2 rounded-full", data ? "bg-ok" : "bg-text-faint")} />
      </span>
      {data ? (
        <span className="tabular-nums-all">
          Block {formatBlockNumber(data.head_block)} · lag {data.lag_blocks}
        </span>
      ) : (
        <span>Connecting…</span>
      )}
    </div>
  );
}

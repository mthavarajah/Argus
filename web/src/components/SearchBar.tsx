"use client";

import { Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

const ADDRESS_RE = /^0x[a-fA-F0-9]{40}$/;
const TX_HASH_RE = /^0x[a-fA-F0-9]{64}$/;

export function SearchBar() {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const [value, setValue] = useState("");
  const [error, setError] = useState(false);

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        inputRef.current?.focus();
        inputRef.current?.select();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = value.trim();
    if (ADDRESS_RE.test(trimmed)) {
      setError(false);
      router.push(`/address/${trimmed}`);
    } else if (TX_HASH_RE.test(trimmed)) {
      setError(false);
      router.push(`/tx/${trimmed}`);
    } else {
      setError(true);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="relative w-full max-w-md">
      <Search className="text-text-faint pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2" />
      <input
        ref={inputRef}
        value={value}
        onChange={(e) => {
          setValue(e.target.value);
          if (error) setError(false);
        }}
        placeholder="Search address or tx hash…"
        spellCheck={false}
        autoComplete="off"
        className="border-border bg-surface-1 text-foreground placeholder:text-text-faint focus:border-brand focus:ring-brand h-8 w-full rounded-md border py-1 pr-16 pl-8 font-mono text-xs placeholder:font-sans focus:ring-1 focus:outline-none"
      />
      <kbd className="border-border text-text-faint pointer-events-none absolute top-1/2 right-2 -translate-y-1/2 rounded border px-1 py-0.5 font-sans text-[10px]">
        ⌘K
      </kbd>
      {error && (
        <p className="text-sev-critical absolute top-full left-0 mt-1 text-xs">
          Enter a valid 0x address or transaction hash
        </p>
      )}
    </form>
  );
}

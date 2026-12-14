import { Search } from "lucide-react";

import { SearchBar } from "@/components/SearchBar";

export default function InvestigateLandingPage() {
  return (
    <div className="flex flex-col items-center justify-center gap-4 py-24 text-center">
      <Search className="text-text-faint size-8" />
      <h1 className="text-foreground text-lg font-semibold">Investigate an address</h1>
      <p className="text-text-muted max-w-md text-sm">
        Search any address to see its risk level, counterparty graph and transfer history, or paste a
        transaction hash to trace its fund flow.
      </p>
      <SearchBar />
    </div>
  );
}

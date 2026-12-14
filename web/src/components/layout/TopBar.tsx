import { SearchBar } from "@/components/SearchBar";

export function TopBar() {
  return (
    <header className="border-border bg-background flex h-14 shrink-0 items-center justify-between gap-4 border-b px-6">
      <SearchBar />
      <span className="text-text-faint text-xs">A hundred eyes on the chain</span>
    </header>
  );
}

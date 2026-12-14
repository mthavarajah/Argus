import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";

import { Sidebar } from "@/components/layout/Sidebar";
import { TopBar } from "@/components/layout/TopBar";
import { QueryProvider } from "@/components/providers/query-provider";
import { TooltipProvider } from "@/components/ui/tooltip";

import "./globals.css";

const inter = Inter({
  variable: "--font-sans-override",
  subsets: ["latin"],
});

const jetbrainsMono = JetBrains_Mono({
  variable: "--font-mono-override",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Argus — a hundred eyes on the chain",
  description:
    "Custom EVM chain indexer and fund-flow investigation tool: reorg-safe ingestion, real-time sanctions screening, address graphs and Sankey flows.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html
      lang="en"
      className={`${inter.variable} ${jetbrainsMono.variable} dark h-full antialiased`}
      style={
        {
          "--font-sans": "var(--font-sans-override), ui-sans-serif, system-ui, sans-serif",
          "--font-mono": "var(--font-mono-override), ui-monospace, monospace",
        } as React.CSSProperties
      }
    >
      <body className="bg-background text-foreground flex h-full min-h-screen flex-col">
        <QueryProvider>
          <TooltipProvider delay={200}>
            <div className="flex h-screen overflow-hidden">
              <Sidebar />
              <div className="flex min-w-0 flex-1 flex-col">
                <TopBar />
                <main className="flex-1 overflow-y-auto">
                  <div className="mx-auto max-w-[1440px] px-6 py-6">{children}</div>
                </main>
              </div>
            </div>
          </TooltipProvider>
        </QueryProvider>
      </body>
    </html>
  );
}

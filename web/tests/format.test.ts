import { describe, expect, it } from "vitest";

import { formatAmount, formatRelativeTime, shortenAddress, shortenTxHash } from "@/lib/format";

describe("shortenAddress", () => {
  it("shortens a standard 42-char address", () => {
    expect(shortenAddress("0xF977814e90dA44bFA03b6295A0616a897441aceC")).toBe("0xF977…aceC");
  });

  it("leaves short strings untouched", () => {
    expect(shortenAddress("0xabc")).toBe("0xabc");
  });
});

describe("shortenTxHash", () => {
  it("shortens a 66-char tx hash with 6 leading/trailing chars", () => {
    const hash = "0x" + "ab".repeat(32);
    expect(shortenTxHash(hash)).toBe("0xababab…ababab");
  });
});

describe("formatAmount", () => {
  it("shows exact value below 1M", () => {
    expect(formatAmount(1234.5)).toBe("1,234.5");
  });

  it("compacts values at or above 1M", () => {
    expect(formatAmount(12_400_000)).toBe("12.4M");
  });

  it("handles string input", () => {
    expect(formatAmount("2500000")).toBe("2.5M");
  });

  it("passes through non-numeric input unchanged", () => {
    expect(formatAmount("not-a-number")).toBe("not-a-number");
  });
});

describe("formatRelativeTime", () => {
  const now = new Date("2026-01-01T00:10:00Z");

  it("shows 'just now' for very recent timestamps", () => {
    expect(formatRelativeTime(new Date("2026-01-01T00:09:58Z").toISOString(), now)).toBe("just now");
  });

  it("shows seconds for under a minute", () => {
    expect(formatRelativeTime(new Date("2026-01-01T00:09:30Z").toISOString(), now)).toBe("30s ago");
  });

  it("shows minutes for under an hour", () => {
    expect(formatRelativeTime(new Date("2026-01-01T00:00:00Z").toISOString(), now)).toBe("10m ago");
  });

  it("shows hours for under a day", () => {
    expect(formatRelativeTime(new Date("2025-12-31T22:10:00Z").toISOString(), now)).toBe("2h ago");
  });
});

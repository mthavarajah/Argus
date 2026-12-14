import type {
  AddressSummary,
  AlertOut,
  GraphResponse,
  HealthResponse,
  PaginatedTransfers,
  SankeyResponse,
  Severity,
  StatsResponse,
  TransferOut,
} from "@/lib/types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, params?: Record<string, string | number | undefined>): Promise<T> {
  const url = new URL(path, API_URL);
  if (params) {
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined) url.searchParams.set(key, String(value));
    }
  }
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    throw new ApiError(res.status, `${res.status} ${res.statusText} for ${path}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  stats: () => request<StatsResponse>("/stats"),
  latestTransfers: (limit = 50) => request<TransferOut[]>("/transfers/latest", { limit }),
  addressSummary: (address: string) => request<AddressSummary>(`/address/${address}`),
  addressTransfers: (address: string, limit = 50, cursor?: string) =>
    request<PaginatedTransfers>(`/address/${address}/transfers`, { limit, cursor }),
  addressGraph: (address: string, depth: 1 | 2 = 1, minAmount = 0, token?: string) =>
    request<GraphResponse>(`/address/${address}/graph`, {
      depth,
      min_amount: minAmount,
      token,
    }),
  txFlow: (hash: string) => request<SankeyResponse>(`/tx/${hash}/flow`),
  flowsSankey: (token?: string, hours = 24) => request<SankeyResponse>("/flows/sankey", { token, hours }),
  alerts: (severity?: Severity, limit = 50) => request<AlertOut[]>("/alerts", { severity, limit }),
};

export { ApiError };

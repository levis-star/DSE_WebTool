// Thin typed client for the DSE Investor Intelligence API.

export const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const TOKEN_KEY = "dse_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

type Options = RequestInit & { auth?: boolean };

async function request<T>(path: string, opts: Options = {}): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(opts.headers as Record<string, string>),
  };
  if (opts.auth) {
    const token = getToken();
    if (token) headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_URL}${path}`, { ...opts, headers });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      /* ignore */
    }
    throw new Error(typeof detail === "string" ? detail : "Request failed");
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

// ---------- Types ----------
export interface Stock {
  id: number;
  symbol: string;
  name: string;
  sector: string;
  description?: string;
  price: number;
  market_cap?: number;
  pe_ratio?: number;
  eps?: number;
  dividend_yield?: number;
  prev_close: number;
  day_change: number;
  day_change_pct: number;
  volume: number;
  turnover: number;
  listing_date?: string;
  last_updated: string;
}

export interface PricePoint {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  turnover: number;
  trades: number;
}

export interface Analytics {
  symbol: string;
  current_price: number;
  return_1m?: number;
  return_6m?: number;
  return_1y?: number;
  return_3y?: number;
  return_5y?: number;
  return_all?: number;
  highest: number;
  lowest: number;
  average: number;
  volatility: number;
}

export interface Dividend {
  id: number;
  amount: number;
  record_date: string;
  payment_date?: string;
  dividend_yield?: number;
  year: number;
}

export interface Announcement {
  id: number;
  stock_id?: number;
  title: string;
  category: string;
  date: string;
  link?: string;
}

export interface MarketOverview {
  total_volume: number;
  total_turnover: number;
  gainers_count: number;
  losers_count: number;
  unchanged_count: number;
  last_updated: string;
  top_gainers: Stock[];
  top_losers: Stock[];
  most_active: Stock[];
}

export interface SectorStock {
  symbol: string;
  name: string;
  price: number;
  day_change_pct: number;
}

export interface Sector {
  sector: string;
  stock_count: number;
  avg_change_pct: number;
  total_market_cap: number;
  leader?: string;
  stocks: SectorStock[];
}

export interface Watchlist {
  id: number;
  user_id: number;
  name: string;
  description?: string;
  created_at: string;
  stocks: Stock[];
}

export interface Alert {
  id: number;
  stock_id: number;
  condition: string;
  target_price: number;
  is_active: boolean;
  is_triggered: boolean;
  triggered_at?: string;
  triggered_price?: number;
  created_at: string;
  stock: Stock;
}

export interface User {
  id: number;
  email: string;
  username: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface Suggestion {
  symbol: string;
  name: string;
  price: number;
  action: "BUY" | "HOLD" | "SELL";
  reason: string;
  score: number;
  timing: string;
  horizon: string;
  valid_until?: string;
}

export interface Suggestions {
  buys: Suggestion[];
  holds: Suggestion[];
  sells: Suggestion[];
  generated_at: string;
}

export interface SignalFactor {
  label: string;
  value: string;
  sentiment: "positive" | "negative" | "neutral";
}

export interface StockSignal {
  symbol: string;
  name: string;
  price: number;
  action: "BUY" | "HOLD" | "SELL";
  score: number;
  confidence: string;
  summary: string;
  timing: string;
  horizon: string;
  valid_until?: string;
  reasons: string[];
  factors: SignalFactor[];
  generated_at: string;
}

// ---------- API ----------
export const api = {
  // auth
  async login(email: string, password: string) {
    const form = new URLSearchParams();
    form.append("username", email);
    form.append("password", password);
    const res = await fetch(`${API_URL}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: form.toString(),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || "Login failed");
    }
    return res.json() as Promise<{ access_token: string; token_type: string }>;
  },
  register: (email: string, username: string, password: string) =>
    request<User>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, username, password }),
    }),
  me: () => request<User>("/auth/me", { auth: true }),

  // stocks
  stocks: (sort?: string) =>
    request<Stock[]>(`/api/stocks${sort ? `?sort=${sort}` : ""}`),
  stock: (symbol: string) => request<Stock>(`/api/stocks/${symbol}`),
  history: (symbol: string, range = "1y") =>
    request<PricePoint[]>(`/api/stocks/${symbol}/history?range=${range}`),
  analytics: (symbol: string) =>
    request<Analytics>(`/api/stocks/${symbol}/analytics`),
  signal: (symbol: string) =>
    request<StockSignal>(`/api/stocks/${symbol}/signal`),
  dividends: (symbol: string) =>
    request<Dividend[]>(`/api/stocks/${symbol}/dividends`),
  stockAnnouncements: (symbol: string) =>
    request<Announcement[]>(`/api/stocks/${symbol}/announcements`),
  search: (q: string) =>
    request<SectorStock[] & { sector: string }[]>(
      `/api/search?q=${encodeURIComponent(q)}`,
    ),

  // market
  overview: () => request<MarketOverview>("/api/market/overview"),
  refreshMarket: () =>
    request<MarketOverview>("/api/market/refresh", { method: "POST" }),
  sectors: () => request<Sector[]>("/api/sectors"),
  announcements: () => request<Announcement[]>("/api/announcements"),
  marketSignals: () => request<Suggestions>("/api/market/signals"),

  // watchlist
  watchlists: () => request<Watchlist[]>("/api/watchlist", { auth: true }),
  createWatchlist: (name: string, description: string) =>
    request<Watchlist>("/api/watchlist", {
      method: "POST",
      auth: true,
      body: JSON.stringify({ name, description }),
    }),
  addToWatchlist: (watchlistId: number, stockId: number) =>
    request(`/api/watchlist/${watchlistId}/add/${stockId}`, {
      method: "POST",
      auth: true,
    }),
  removeFromWatchlist: (watchlistId: number, stockId: number) =>
    request(`/api/watchlist/${watchlistId}/remove/${stockId}`, {
      method: "DELETE",
      auth: true,
    }),

  // alerts
  alerts: () => request<Alert[]>("/api/alerts", { auth: true }),
  createAlert: (stock_id: number, condition: string, target_price: number) =>
    request<Alert>("/api/alerts", {
      method: "POST",
      auth: true,
      body: JSON.stringify({ stock_id, condition, target_price }),
    }),
  deleteAlert: (id: number) =>
    request(`/api/alerts/${id}`, { method: "DELETE", auth: true }),
};

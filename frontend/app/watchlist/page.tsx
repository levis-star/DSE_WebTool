"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api, Watchlist, Stock } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { Card, Spinner, Button, Empty } from "../../components/ui";
import { fmtPrice, fmtPct, pctColor } from "../../lib/format";

export default function WatchlistPage() {
  const { user, loading } = useAuth();
  const [watchlists, setWatchlists] = useState<Watchlist[] | null>(null);
  const [stocks, setStocks] = useState<Stock[]>([]);
  const [err, setErr] = useState("");

  async function reload() {
    setWatchlists(await api.watchlists());
  }

  useEffect(() => {
    if (!user) return;
    reload().catch((e) => setErr(e.message));
    api.stocks().then(setStocks).catch(() => {});
  }, [user]);

  if (loading) return <Spinner />;
  if (!user)
    return (
      <Card className="text-center">
        <p className="text-slate-300">Please sign in to view your watchlists.</p>
        <div className="mt-4">
          <Link href="/login"><Button>Sign in</Button></Link>
        </div>
      </Card>
    );
  if (err) return <Card className="text-rose-300">Error: {err}</Card>;
  if (!watchlists) return <Spinner label="Loading watchlists..." />;

  async function createWatchlist() {
    const name = prompt("Watchlist name:", "My Watchlist");
    if (!name) return;
    await api.createWatchlist(name, "");
    await reload();
  }

  async function add(wid: number, symbol: string) {
    const s = stocks.find((x) => x.symbol === symbol);
    if (!s) return;
    await api.addToWatchlist(wid, s.id);
    await reload();
  }

  async function remove(wid: number, stockId: number) {
    await api.removeFromWatchlist(wid, stockId);
    await reload();
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">Watchlists</h1>
        <Button variant="ghost" onClick={createWatchlist}>+ New watchlist</Button>
      </div>

      {watchlists.length === 0 && <Empty>No watchlists yet. Create one to start tracking stocks.</Empty>}

      {watchlists.map((w) => (
        <Card key={w.id}>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-semibold">{w.name}</h2>
            <select
              defaultValue=""
              onChange={(e) => e.target.value && add(w.id, e.target.value)}
              className="rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-sm"
            >
              <option value="">+ Add stock…</option>
              {stocks
                .filter((s) => !w.stocks.some((ws) => ws.id === s.id))
                .map((s) => (
                  <option key={s.symbol} value={s.symbol}>{s.symbol} — {s.name}</option>
                ))}
            </select>
          </div>
          {w.stocks.length ? (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase text-slate-500">
                  <tr>
                    <th className="pb-2">Symbol</th>
                    <th className="pb-2">Company</th>
                    <th className="pb-2 text-right">Price</th>
                    <th className="pb-2 text-right">Change</th>
                    <th className="pb-2 text-right"></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {w.stocks.map((s) => (
                    <tr key={s.id}>
                      <td className="py-2">
                        <Link href={`/stocks/${s.symbol}`} className="font-semibold text-cyan-300 hover:underline">
                          {s.symbol}
                        </Link>
                      </td>
                      <td className="py-2 text-slate-300">{s.name}</td>
                      <td className="py-2 text-right text-slate-200">{fmtPrice(s.price)}</td>
                      <td className={`py-2 text-right ${pctColor(s.day_change_pct)}`}>{fmtPct(s.day_change_pct)}</td>
                      <td className="py-2 text-right">
                        <button onClick={() => remove(w.id, s.id)} className="text-xs text-rose-400 hover:underline">
                          Remove
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <Empty>No stocks in this watchlist yet.</Empty>
          )}
        </Card>
      ))}
    </div>
  );
}

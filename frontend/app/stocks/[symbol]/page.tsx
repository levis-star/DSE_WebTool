"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import {
  api,
  Stock,
  PricePoint,
  Analytics,
  Dividend,
  Announcement,
  Watchlist,
} from "../../../lib/api";
import { useAuth } from "../../../lib/auth";
import { Card, StatCard, Spinner, Badge, Button, Empty } from "../../../components/ui";
import { PriceArea, VolumeBar } from "../../../components/PriceChart";
import TradeSignal from "../../../components/TradeSignal";
import { fmtPrice, fmtPct, pctColor, fmtCompact, fmtDate, fmtTZS } from "../../../lib/format";

const RANGES = ["1m", "6m", "1y", "3y", "5y", "max"];

export default function StockDetailPage() {
  const { symbol } = useParams<{ symbol: string }>();
  const sym = String(symbol).toUpperCase();
  const { user } = useAuth();

  const [stock, setStock] = useState<Stock | null>(null);
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [history, setHistory] = useState<PricePoint[]>([]);
  const [dividends, setDividends] = useState<Dividend[]>([]);
  const [news, setNews] = useState<Announcement[]>([]);
  const [range, setRange] = useState("1y");
  const [err, setErr] = useState("");
  const [watchlists, setWatchlists] = useState<Watchlist[]>([]);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    Promise.all([
      api.stock(sym),
      api.analytics(sym),
      api.dividends(sym),
      api.stockAnnouncements(sym),
    ])
      .then(([s, a, d, n]) => {
        setStock(s);
        setAnalytics(a);
        setDividends(d);
        setNews(n);
      })
      .catch((e) => setErr(e.message));
  }, [sym]);

  useEffect(() => {
    api.history(sym, range).then(setHistory).catch(() => {});
  }, [sym, range]);

  useEffect(() => {
    if (user) api.watchlists().then(setWatchlists).catch(() => {});
  }, [user]);

  async function addToWatchlist(wid: number) {
    if (!stock) return;
    try {
      await api.addToWatchlist(wid, stock.id);
      setMsg("Added to watchlist.");
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  async function createAlert(condition: string) {
    if (!stock) return;
    const v = prompt(`Alert when ${sym} goes ${condition} price (TZS):`, fmtPrice(stock.price).replace(/,/g, ""));
    if (!v) return;
    try {
      await api.createAlert(stock.id, condition, parseFloat(v));
      setMsg(`Alert created: ${sym} ${condition} ${v}`);
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  if (err) return <Card className="text-rose-300">Error: {err}</Card>;
  if (!stock || !analytics) return <Spinner label={`Loading ${sym}...`} />;

  return (
    <div className="space-y-6">
      {/* header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-3xl font-bold text-cyan-300">{stock.symbol}</h1>
            <Badge>{stock.sector}</Badge>
          </div>
          <p className="mt-1 text-slate-300">{stock.name}</p>
        </div>
        <div className="text-right">
          <p className="text-3xl font-bold">{fmtPrice(stock.price)}</p>
          <p className={`text-sm font-medium ${pctColor(stock.day_change_pct)}`}>
            {stock.day_change >= 0 ? "+" : ""}
            {fmtPrice(stock.day_change)} ({fmtPct(stock.day_change_pct)})
          </p>
        </div>
      </div>

      {user && (
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="ghost" onClick={() => createAlert("ABOVE")}>+ Alert above</Button>
          <Button variant="ghost" onClick={() => createAlert("BELOW")}>+ Alert below</Button>
          {watchlists.length > 0 && (
            <select
              onChange={(e) => e.target.value && addToWatchlist(Number(e.target.value))}
              defaultValue=""
              className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm"
            >
              <option value="">+ Add to watchlist…</option>
              {watchlists.map((w) => (
                <option key={w.id} value={w.id}>{w.name}</option>
              ))}
            </select>
          )}
          {msg && <span className="text-sm text-emerald-400">{msg}</span>}
        </div>
      )}

      {/* trading signal — is it the time to buy this share? */}
      <TradeSignal symbol={sym} />

      {/* chart */}
      <Card>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-semibold">Price History</h2>
          <div className="flex gap-1">
            {RANGES.map((r) => (
              <button
                key={r}
                onClick={() => setRange(r)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium uppercase transition ${
                  range === r ? "bg-cyan-500 text-slate-950" : "text-slate-400 hover:bg-slate-800"
                }`}
              >
                {r}
              </button>
            ))}
          </div>
        </div>
        {history.length ? (
          <>
            <PriceArea data={history} />
            <div className="mt-2">
              <VolumeBar data={history} />
            </div>
          </>
        ) : (
          <Spinner label="Loading chart..." />
        )}
      </Card>

      {/* analytics */}
      <div>
        <h2 className="mb-3 font-semibold">Performance</h2>
        <div className="grid gap-3 grid-cols-2 md:grid-cols-3 lg:grid-cols-6">
          <StatCard label="1 Year" value={fmtPct(analytics.return_1y)} accent={pctColor(analytics.return_1y)} />
          <StatCard label="3 Year" value={fmtPct(analytics.return_3y)} accent={pctColor(analytics.return_3y)} />
          <StatCard label="5 Year" value={fmtPct(analytics.return_5y)} accent={pctColor(analytics.return_5y)} />
          <StatCard label="All Time" value={fmtPct(analytics.return_all)} accent={pctColor(analytics.return_all)} />
          <StatCard label="Volatility" value={fmtPct(analytics.volatility)} />
          <StatCard label="Avg Price" value={fmtPrice(analytics.average)} />
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        {/* key stats */}
        <Card>
          <h2 className="mb-3 font-semibold">Key Statistics</h2>
          <dl className="space-y-2 text-sm">
            {[
              ["Market Cap", fmtTZS(stock.market_cap)],
              ["P/E Ratio", stock.pe_ratio?.toFixed(2) ?? "-"],
              ["EPS", stock.eps ? fmtPrice(stock.eps) : "-"],
              ["Dividend Yield", stock.dividend_yield ? `${stock.dividend_yield.toFixed(2)}%` : "-"],
              ["52w High", fmtPrice(analytics.highest)],
              ["52w Low", fmtPrice(analytics.lowest)],
              ["Volume", fmtCompact(stock.volume)],
              ["Listed", fmtDate(stock.listing_date)],
            ].map(([k, v]) => (
              <div key={k} className="flex justify-between border-b border-slate-800/60 pb-1.5">
                <dt className="text-slate-400">{k}</dt>
                <dd className="font-medium text-slate-200">{v}</dd>
              </div>
            ))}
          </dl>
        </Card>

        {/* dividends */}
        <Card>
          <h2 className="mb-3 font-semibold">Dividend History</h2>
          {dividends.length ? (
            <table className="w-full text-sm">
              <thead className="text-left text-xs uppercase text-slate-500">
                <tr>
                  <th className="pb-2">Year</th>
                  <th className="pb-2 text-right">Amount</th>
                  <th className="pb-2 text-right">Yield</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {dividends.map((d) => (
                  <tr key={d.id}>
                    <td className="py-1.5 text-slate-300">{d.year}</td>
                    <td className="py-1.5 text-right text-slate-200">{fmtPrice(d.amount)}</td>
                    <td className="py-1.5 text-right text-emerald-400">{d.dividend_yield?.toFixed(2)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <Empty>No dividend records.</Empty>
          )}
        </Card>

        {/* announcements */}
        <Card>
          <h2 className="mb-3 font-semibold">Announcements</h2>
          {news.length ? (
            <div className="space-y-2">
              {news.map((a) => (
                <div key={a.id} className="rounded-lg bg-slate-900/40 px-3 py-2">
                  <p className="text-sm text-slate-200">{a.title}</p>
                  <div className="mt-1 flex items-center justify-between">
                    <span className="text-xs text-slate-500">{fmtDate(a.date)}</span>
                    <Badge color="cyan">{a.category}</Badge>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <Empty>No announcements.</Empty>
          )}
        </Card>
      </div>

      {stock.description && (
        <Card>
          <h2 className="mb-2 font-semibold">About {stock.name}</h2>
          <p className="text-sm leading-relaxed text-slate-300">{stock.description}</p>
        </Card>
      )}
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api, MarketOverview, Stock, Announcement } from "../lib/api";
import { Card, StatCard, Spinner, Badge, Button } from "../components/ui";
import { fmtPrice, fmtPct, pctColor, fmtCompact, fmtDate } from "../lib/format";
import { TrendingUp, TrendingDown, Activity, RefreshCw } from "lucide-react";
import Suggestions from "../components/Suggestions";

function MoverRow({ s }: { s: Stock }) {
  return (
    <Link
      href={`/stocks/${s.symbol}`}
      className="flex items-center justify-between rounded-lg px-3 py-2 transition hover:bg-slate-800/60"
    >
      <div>
        <span className="font-semibold text-cyan-300">{s.symbol}</span>
        <span className="ml-2 text-xs text-slate-500">{fmtPrice(s.price)}</span>
      </div>
      <span className={`text-sm font-medium ${pctColor(s.day_change_pct)}`}>{fmtPct(s.day_change_pct)}</span>
    </Link>
  );
}

export default function DashboardPage() {
  const [ov, setOv] = useState<MarketOverview | null>(null);
  const [news, setNews] = useState<Announcement[]>([]);
  const [err, setErr] = useState("");
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    Promise.all([api.overview(), api.announcements()])
      .then(([o, n]) => {
        setOv(o);
        setNews(n.slice(0, 6));
      })
      .catch((e) => setErr(e.message));
  }, []);

  async function refresh() {
    setRefreshing(true);
    try {
      setOv(await api.refreshMarket());
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setRefreshing(false);
    }
  }

  if (err)
    return (
      <Card className="border-rose-900 bg-rose-950/30 text-rose-300">
        Could not reach the API: {err}. Is the backend running on port 8000?
      </Card>
    );
  if (!ov) return <Spinner label="Loading market data..." />;

  const breadth = ov.gainers_count + ov.losers_count + ov.unchanged_count || 1;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-sm uppercase tracking-[0.3em] text-cyan-400">Dar es Salaam Stock Exchange</p>
          <h1 className="mt-1 text-3xl font-bold">Market Overview</h1>
          <p className="mt-1 text-sm text-slate-400">
            Last updated {new Date(ov.last_updated).toLocaleString("en-GB")}
          </p>
        </div>
        <Button variant="ghost" onClick={refresh} disabled={refreshing}>
          <span className="flex items-center gap-2">
            <RefreshCw size={15} className={refreshing ? "animate-spin" : ""} />
            {refreshing ? "Refreshing..." : "Refresh market"}
          </span>
        </Button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Gainers" value={ov.gainers_count} accent="text-emerald-400" sub="advancing today" />
        <StatCard label="Losers" value={ov.losers_count} accent="text-rose-400" sub="declining today" />
        <StatCard label="Total Volume" value={fmtCompact(ov.total_volume)} sub="shares traded" />
        <StatCard label="Total Turnover" value={"TZS " + fmtCompact(ov.total_turnover)} sub="market value" />
      </div>

      <Card>
        <div className="mb-2 flex justify-between text-xs text-slate-400">
          <span>Market breadth</span>
          <span>
            {ov.gainers_count} up · {ov.losers_count} down · {ov.unchanged_count} flat
          </span>
        </div>
        <div className="flex h-3 overflow-hidden rounded-full bg-slate-800">
          <div className="bg-emerald-500" style={{ width: `${(ov.gainers_count / breadth) * 100}%` }} />
          <div className="bg-slate-600" style={{ width: `${(ov.unchanged_count / breadth) * 100}%` }} />
          <div className="bg-rose-500" style={{ width: `${(ov.losers_count / breadth) * 100}%` }} />
        </div>
      </Card>

      <Suggestions />

      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <h2 className="mb-2 flex items-center gap-2 font-semibold text-emerald-400">
            <TrendingUp size={18} /> Top Gainers
          </h2>
          <div className="space-y-1">
            {ov.top_gainers.map((s) => (
              <MoverRow key={s.symbol} s={s} />
            ))}
          </div>
        </Card>
        <Card>
          <h2 className="mb-2 flex items-center gap-2 font-semibold text-rose-400">
            <TrendingDown size={18} /> Top Losers
          </h2>
          <div className="space-y-1">
            {ov.top_losers.map((s) => (
              <MoverRow key={s.symbol} s={s} />
            ))}
          </div>
        </Card>
        <Card>
          <h2 className="mb-2 flex items-center gap-2 font-semibold text-cyan-300">
            <Activity size={18} /> Most Active
          </h2>
          <div className="space-y-1">
            {ov.most_active.map((s) => (
              <MoverRow key={s.symbol} s={s} />
            ))}
          </div>
        </Card>
      </div>

      <Card>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-semibold">Latest Announcements</h2>
          <Link href="/stocks" className="text-sm text-cyan-400 hover:underline">
            View all stocks →
          </Link>
        </div>
        <div className="space-y-2">
          {news.map((a) => (
            <div key={a.id} className="flex items-start justify-between gap-3 rounded-lg bg-slate-900/40 px-3 py-2">
              <div>
                <p className="text-sm text-slate-200">{a.title}</p>
                <p className="text-xs text-slate-500">{fmtDate(a.date)}</p>
              </div>
              <Badge color="cyan">{a.category}</Badge>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}

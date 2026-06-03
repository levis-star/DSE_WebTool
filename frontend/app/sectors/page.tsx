"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api, Sector } from "../../lib/api";
import { Card, Spinner, Badge } from "../../components/ui";
import { fmtPct, pctColor, fmtPrice, fmtCompact } from "../../lib/format";

export default function SectorsPage() {
  const [sectors, setSectors] = useState<Sector[] | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.sectors().then(setSectors).catch((e) => setErr(e.message));
  }, []);

  if (err) return <Card className="text-rose-300">Error: {err}</Card>;
  if (!sectors) return <Spinner label="Loading sectors..." />;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-3xl font-bold">Sector Analytics</h1>
        <p className="mt-1 text-sm text-slate-400">Compare performance across DSE sectors</p>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {sectors.map((sec) => (
          <Card key={sec.sector}>
            <div className="mb-3 flex items-start justify-between">
              <div>
                <h2 className="font-semibold text-slate-100">{sec.sector}</h2>
                <p className="text-xs text-slate-500">
                  {sec.stock_count} stocks · Mkt cap TZS {fmtCompact(sec.total_market_cap)}
                </p>
              </div>
              <div className="text-right">
                <p className={`text-lg font-bold ${pctColor(sec.avg_change_pct)}`}>{fmtPct(sec.avg_change_pct)}</p>
                {sec.leader && <Badge color="cyan">Leader {sec.leader}</Badge>}
              </div>
            </div>
            <div className="space-y-1">
              {sec.stocks
                .slice()
                .sort((a, b) => b.day_change_pct - a.day_change_pct)
                .map((s) => (
                  <Link
                    key={s.symbol}
                    href={`/stocks/${s.symbol}`}
                    className="flex items-center justify-between rounded-md px-2 py-1.5 text-sm transition hover:bg-slate-800/60"
                  >
                    <span>
                      <span className="font-medium text-cyan-300">{s.symbol}</span>
                      <span className="ml-2 text-xs text-slate-500">{fmtPrice(s.price)}</span>
                    </span>
                    <span className={pctColor(s.day_change_pct)}>{fmtPct(s.day_change_pct)}</span>
                  </Link>
                ))}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

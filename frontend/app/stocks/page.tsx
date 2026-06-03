"use client";

import { useEffect, useMemo, useState } from "react";
import { api, Stock } from "../../lib/api";
import { Spinner, Card } from "../../components/ui";
import StockTable from "../../components/StockTable";

export default function StocksPage() {
  const [stocks, setStocks] = useState<Stock[] | null>(null);
  const [q, setQ] = useState("");
  const [sector, setSector] = useState("All");
  const [err, setErr] = useState("");

  useEffect(() => {
    api.stocks().then(setStocks).catch((e) => setErr(e.message));
  }, []);

  const sectors = useMemo(
    () => ["All", ...Array.from(new Set((stocks || []).map((s) => s.sector))).sort()],
    [stocks],
  );

  const filtered = useMemo(() => {
    if (!stocks) return [];
    return stocks.filter(
      (s) =>
        (sector === "All" || s.sector === sector) &&
        (q === "" ||
          s.symbol.toLowerCase().includes(q.toLowerCase()) ||
          s.name.toLowerCase().includes(q.toLowerCase())),
    );
  }, [stocks, q, sector]);

  if (err) return <Card className="text-rose-300">Error: {err}</Card>;
  if (!stocks) return <Spinner label="Loading stocks..." />;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-3xl font-bold">Listed Stocks</h1>
        <p className="mt-1 text-sm text-slate-400">{stocks.length} companies listed on the DSE</p>
      </div>

      <div className="flex flex-wrap gap-3">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Filter by name or symbol..."
          className="flex-1 rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-sm outline-none focus:border-cyan-500"
        />
        <select
          value={sector}
          onChange={(e) => setSector(e.target.value)}
          className="rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-sm outline-none focus:border-cyan-500"
        >
          {sectors.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </div>

      {filtered.length ? (
        <StockTable stocks={filtered} />
      ) : (
        <Card className="text-center text-slate-400">No stocks match your filter.</Card>
      )}
    </div>
  );
}

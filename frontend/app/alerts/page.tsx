"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api, Alert, Stock } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { Card, Spinner, Button, Empty, Badge } from "../../components/ui";
import { fmtPrice } from "../../lib/format";

export default function AlertsPage() {
  const { user, loading } = useAuth();
  const [alerts, setAlerts] = useState<Alert[] | null>(null);
  const [stocks, setStocks] = useState<Stock[]>([]);
  const [err, setErr] = useState("");

  const [sym, setSym] = useState("");
  const [cond, setCond] = useState("ABOVE");
  const [target, setTarget] = useState("");

  async function reload() {
    setAlerts(await api.alerts());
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
        <p className="text-slate-300">Please sign in to manage price alerts.</p>
        <div className="mt-4">
          <Link href="/login"><Button>Sign in</Button></Link>
        </div>
      </Card>
    );
  if (err) return <Card className="text-rose-300">Error: {err}</Card>;
  if (!alerts) return <Spinner label="Loading alerts..." />;

  async function create() {
    const s = stocks.find((x) => x.symbol === sym);
    if (!s || !target) return setErr("Pick a stock and target price.");
    try {
      await api.createAlert(s.id, cond, parseFloat(target));
      setTarget("");
      setErr("");
      await reload();
    } catch (e: any) {
      setErr(e.message);
    }
  }

  async function remove(id: number) {
    await api.deleteAlert(id);
    await reload();
  }

  const active = alerts.filter((a) => !a.is_triggered);
  const triggered = alerts.filter((a) => a.is_triggered);

  function Row({ a }: { a: Alert }) {
    return (
      <div className="flex items-center justify-between rounded-lg bg-slate-900/40 px-3 py-2">
        <div className="flex items-center gap-3">
          <Link href={`/stocks/${a.stock.symbol}`} className="font-semibold text-cyan-300 hover:underline">
            {a.stock.symbol}
          </Link>
          <span className="text-sm text-slate-300">
            {a.condition === "ABOVE" ? "≥" : "≤"} {fmtPrice(a.target_price)}
          </span>
          <span className="text-xs text-slate-500">now {fmtPrice(a.stock.price)}</span>
          {a.is_triggered ? <Badge color="amber">Triggered</Badge> : <Badge color="green">Active</Badge>}
        </div>
        <button onClick={() => remove(a.id)} className="text-xs text-rose-400 hover:underline">
          Delete
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">Price Alerts</h1>

      <Card>
        <h2 className="mb-3 font-semibold">Create Alert</h2>
        <div className="flex flex-wrap items-end gap-3">
          <select
            value={sym}
            onChange={(e) => setSym(e.target.value)}
            className="rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-sm"
          >
            <option value="">Select stock…</option>
            {stocks.map((s) => (
              <option key={s.symbol} value={s.symbol}>{s.symbol} — {fmtPrice(s.price)}</option>
            ))}
          </select>
          <select
            value={cond}
            onChange={(e) => setCond(e.target.value)}
            className="rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-sm"
          >
            <option value="ABOVE">Rises above</option>
            <option value="BELOW">Falls below</option>
          </select>
          <input
            value={target}
            onChange={(e) => setTarget(e.target.value)}
            type="number"
            placeholder="Target price"
            className="w-32 rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-sm"
          />
          <Button onClick={create}>Create</Button>
          {err && <span className="text-sm text-rose-400">{err}</span>}
        </div>
        <p className="mt-2 text-xs text-slate-500">
          Alerts are evaluated automatically whenever new daily prices are imported.
        </p>
      </Card>

      <Card>
        <h2 className="mb-3 font-semibold">Active Alerts ({active.length})</h2>
        {active.length ? <div className="space-y-2">{active.map((a) => <Row key={a.id} a={a} />)}</div> : <Empty>No active alerts.</Empty>}
      </Card>

      {triggered.length > 0 && (
        <Card>
          <h2 className="mb-3 font-semibold text-amber-300">Triggered ({triggered.length})</h2>
          <div className="space-y-2">{triggered.map((a) => <Row key={a.id} a={a} />)}</div>
        </Card>
      )}
    </div>
  );
}

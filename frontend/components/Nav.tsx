"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "../lib/auth";
import { api } from "../lib/api";
import {
  LayoutDashboard,
  LineChart,
  Star,
  PieChart,
  Bell,
  Search,
  LogOut,
  TrendingUp,
} from "lucide-react";

const LINKS = [
  { href: "/", label: "Market", icon: LayoutDashboard },
  { href: "/stocks", label: "Stocks", icon: LineChart },
  { href: "/sectors", label: "Sectors", icon: PieChart },
  { href: "/watchlist", label: "Watchlist", icon: Star },
  { href: "/alerts", label: "Alerts", icon: Bell },
];

export default function Nav() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout, loading } = useAuth();
  const [q, setQ] = useState("");
  const [results, setResults] = useState<{ symbol: string; name: string }[]>([]);
  const [open, setOpen] = useState(false);
  const boxRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (q.trim().length < 1) {
      setResults([]);
      return;
    }
    const t = setTimeout(async () => {
      try {
        const r = await api.search(q.trim());
        setResults(r as any);
        setOpen(true);
      } catch {
        /* ignore */
      }
    }, 200);
    return () => clearTimeout(t);
  }, [q]);

  useEffect(() => {
    function onClick(e: MouseEvent) {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  function go(symbol: string) {
    setQ("");
    setResults([]);
    setOpen(false);
    router.push(`/stocks/${symbol}`);
  }

  return (
    <nav className="sticky top-0 z-30 border-b border-slate-800 bg-slate-950/90 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center gap-4 px-4 py-3">
        <Link href="/" className="flex items-center gap-2 font-bold text-cyan-400">
          <TrendingUp size={22} />
          <span className="hidden sm:inline">DSE Intelligence</span>
        </Link>

        <div className="hidden items-center gap-1 md:flex">
          {LINKS.map(({ href, label, icon: Icon }) => {
            const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
            return (
              <Link
                key={href}
                href={href}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm transition ${
                  active ? "bg-slate-800 text-cyan-300" : "text-slate-300 hover:bg-slate-800/60"
                }`}
              >
                <Icon size={15} />
                {label}
              </Link>
            );
          })}
        </div>

        <div ref={boxRef} className="relative ml-auto w-40 sm:w-64">
          <div className="flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5">
            <Search size={15} className="text-slate-500" />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              onFocus={() => results.length && setOpen(true)}
              placeholder="Search stocks..."
              className="w-full bg-transparent text-sm text-slate-100 outline-none placeholder:text-slate-500"
            />
          </div>
          {open && results.length > 0 && (
            <div className="absolute mt-1 w-full overflow-hidden rounded-lg border border-slate-800 bg-slate-900 shadow-xl">
              {results.map((r) => (
                <button
                  key={r.symbol}
                  onClick={() => go(r.symbol)}
                  className="flex w-full items-center justify-between px-3 py-2 text-left text-sm hover:bg-slate-800"
                >
                  <span className="font-semibold text-cyan-300">{r.symbol}</span>
                  <span className="truncate pl-2 text-xs text-slate-400">{r.name}</span>
                </button>
              ))}
            </div>
          )}
        </div>

        {!loading &&
          (user ? (
            <div className="flex items-center gap-3">
              <span className="hidden text-sm text-slate-300 sm:inline">{user.username}</span>
              <button onClick={logout} className="text-slate-400 hover:text-rose-400" title="Logout">
                <LogOut size={18} />
              </button>
            </div>
          ) : (
            <Link
              href="/login"
              className="rounded-lg bg-cyan-500 px-3 py-1.5 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
            >
              Sign in
            </Link>
          ))}
      </div>

      {/* mobile links */}
      <div className="flex gap-1 overflow-x-auto px-4 pb-2 md:hidden">
        {LINKS.map(({ href, label }) => {
          const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              className={`whitespace-nowrap rounded-lg px-3 py-1 text-xs ${
                active ? "bg-slate-800 text-cyan-300" : "text-slate-400"
              }`}
            >
              {label}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}

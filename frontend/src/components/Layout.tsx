import { Bot, Car, ClipboardList, Gauge, LayoutDashboard, LogOut, ScanSearch, Stethoscope } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";
import { clearSession, useSession } from "@/lib/auth";
import { cn } from "@/lib/utils";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/vehicles", label: "Vehicles", icon: Car },
  { to: "/diagnose", label: "Diagnose", icon: Stethoscope },
  { to: "/obd", label: "OBD-II Explorer", icon: ScanSearch },
  { to: "/assistant", label: "AI Mechanic", icon: Bot },
  { to: "/history", label: "History", icon: ClipboardList },
];

export function Logo() {
  return (
    <div className="flex items-center gap-2.5">
      <div className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-primary to-accent text-slate-950"><Gauge className="h-5 w-5" aria-hidden /></div>
      <div className="leading-tight">
        <div className="text-[15px] font-bold tracking-tight">AutoSense <span className="text-accent">AI</span></div>
        <div className="text-[10px] text-muted">Understand Your Vehicle</div>
      </div>
    </div>
  );
}

export default function Layout() {
  const session = useSession();
  return (
    <div className="flex min-h-full flex-col md:flex-row">
      <aside className="border-b border-border bg-surface/80 p-4 backdrop-blur md:sticky md:top-0 md:h-screen md:w-60 md:shrink-0 md:border-b-0 md:border-r">
        <Logo />
        <nav className="mt-4 flex gap-1 overflow-x-auto md:mt-8 md:flex-col" aria-label="Main">
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end}
              className={({ isActive }) => cn("flex items-center gap-3 whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                isActive ? "bg-primary/15 text-accent shadow-[inset_2px_0_0] shadow-accent" : "text-muted hover:bg-white/5 hover:text-foreground")}>
              <Icon className="h-4 w-4" aria-hidden /> {label}
            </NavLink>
          ))}
        </nav>
        {session && (
          <div className="mt-4 flex items-center justify-between gap-2 rounded-lg border border-border px-3 py-2 text-xs md:mt-8">
            <span className="min-w-0 truncate text-muted" title={session.identifier}>{session.identifier}</span>
            <button type="button" onClick={clearSession} className="flex shrink-0 items-center gap-1 font-medium text-accent hover:underline"><LogOut className="h-3.5 w-3.5" aria-hidden /> Log out</button>
          </div>
        )}
        <p className="mt-8 hidden text-[11px] leading-relaxed text-muted/80 md:block">
          Preliminary guidance only. AutoSense never replaces an inspection by a qualified mechanic.
        </p>
      </aside>
      <main className="min-w-0 flex-1 p-4 md:p-8"><div className="mx-auto max-w-6xl fade-in"><Outlet /></div></main>
    </div>
  );
}

export function PageHeader({ title, subtitle, children }: { title: string; subtitle?: string; children?: React.ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div><h1 className="text-2xl font-bold tracking-tight">{title}</h1>{subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}</div>
      <div className="flex items-center gap-2">{children}</div>
    </div>
  );
}

export const ErrorNote = ({ message }: { message: string | null }) =>
  message ? <div role="alert" className="rounded-lg border border-sev-critical/40 bg-sev-critical/10 px-3 py-2 text-sm text-sev-high">{message}</div> : null;

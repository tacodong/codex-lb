import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { z } from "zod";

import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { useAuthStore } from "@/features/auth/hooks/use-auth";
import { usePrivacyStore } from "@/hooks/use-privacy";
import { CloudConnect, type Target } from "./cloud-connect";
import { get } from "@/lib/api-client";

const snapshot = z.object({
  status: z.enum(["disabled", "unavailable", "current", "stale"]),
  checked: z.string().nullable(),
  accounts: z.array(z.object({
    alias: z.string(), workspace: z.string().nullable(), plan: z.string().nullable(), state: z.string(),
    lbStatus: z.string().nullish(), reauthAccountId: z.string().nullish(),
    enrollment: z.enum(["connect", "reconnect", "held"]).nullish(),
    qualified: z.boolean().nullish(), accountLabel: z.string().nullish(), workspaceLabel: z.string().nullish(),
    slots: z.number(), busy: z.number(),
    windows: z.array(z.object({
      minutes: z.number().nullable(), remaining: z.number(), reset: z.string().nullable(),
    })),
  })),
  jobs: z.array(z.object({
    id: z.string(), workload: z.string(), revision: z.string().nullable(), seat: z.string().nullable(),
    state: z.string(), thread: z.string().uuid().nullable(), created: z.string(),
    receipt: z.object({
      exit: z.number(), seconds: z.number(), tests: z.number(), skipped: z.number(), failed: z.number(),
    }).nullable(),
  })),
});

type Seat = z.infer<typeof snapshot>["accounts"][number];

function holdReason(seat: Seat) {
  switch (seat.lbStatus) {
    case "reauth_required": return "Re-authenticate in Accounts before connecting to Cloud Compute.";
    case "rate_limited": return "Rate limited. Wait for the limit to reset.";
    case "quota_exceeded": return "Quota exhausted. Wait for the quota to reset.";
    case "paused": return "Paused in Accounts.";
    case "deactivated": return "Deactivated in Accounts.";
    default: return seat.enrollment === "held" ? "Waiting for Codex-LB eligibility." : null;
  }
}

const accountPath = (id: string) => `/accounts?selected=${encodeURIComponent(id)}`;
const localTime = (value: string) => new Date(value).toLocaleString();

export function CloudCompute() {
  const userId = useAuthStore((state) => state.user?.id);
  return <CloudPage key={userId} />;
}

function CloudPage() {
  const { t } = useTranslation();
  const [target, setTarget] = useState<Target>();
  const blurred = usePrivacyStore((s) => s.blurred);
  const { data, isError, refetch } = useQuery({
    queryKey: ["dashboard", "cloud-compute"],
    queryFn: () => get("/api/dashboard/cloud-compute", snapshot),
    refetchInterval: (query) => query.state.data?.status === "disabled" ? false : 30000,
    retry: false,
  });
  if (!isError && !data) return <p role="status">Loading Cloud Compute…</p>;
  if (data?.status === "disabled") return <p>Cloud Compute is disabled on this server.</p>;
  const unavailable = !data || isError || data.status === "unavailable";
  const reauth = data?.accounts.filter((s) => s.lbStatus === "reauth_required" && s.reauthAccountId) ?? [];
  const ready = data?.accounts.filter((s) => !holdReason(s) && s.state === "ready" && s.qualified !== false) ?? [];
  return (
    <section className="space-y-5">
      {target && <CloudConnect target={target} onClose={() => setTarget(undefined)} onRegistered={refetch} />}
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Cloud Compute</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {unavailable ? "Status unavailable" : data.status === "stale" ? "Last known status" :
            `${ready.reduce((sum, s) => sum + Math.max(0, s.slots - s.busy), 0)} available slots · ${data.jobs.filter((j) => j.state === "running").length} running · ${data.jobs.filter((j) => j.state === "queued").length} queued`}
        </p>
      </header>
      {unavailable ? <p role="alert">Cloud dispatcher status is unavailable.</p> : (
        <div className="space-y-4 text-sm">
          {data.checked && <p className="text-xs text-muted-foreground">Capacity checked {localTime(data.checked)}</p>}
          {reauth.length > 0 && (
            <div role="alert" className="space-y-2 rounded-xl border border-amber-500/40 bg-amber-500/10 p-4">
              <p className="font-semibold">Codex-LB re-authentication required</p>
              <p>Open the affected account, choose Re-authenticate, then return here to connect to Cloud Compute.</p>
              <ul className="flex flex-wrap gap-x-5 gap-y-2">
                {reauth.map((seat) => (
                  <li key={seat.alias}>
                    <Link className="break-all font-medium underline underline-offset-4" to={accountPath(seat.reauthAccountId!)}>
                      <span className={blurred ? "privacy-blur" : undefined}>{seat.accountLabel || seat.alias} · {seat.workspaceLabel || seat.workspace}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          )}
          <h2 className="text-lg font-semibold">Accounts</h2>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {data.accounts.map((seat) => (
              <div className="space-y-2 rounded-xl border bg-card p-4" key={seat.alias}>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0 break-words">
                    <strong className={blurred ? "privacy-blur" : undefined}>{seat.accountLabel || seat.alias}</strong>
                    {(seat.workspaceLabel || seat.workspace) &&
                      <p className={blurred ? "privacy-blur" : "text-xs text-muted-foreground"}>{seat.workspaceLabel || seat.workspace}</p>}
                  </div>
                  {seat.lbStatus === "reauth_required" && seat.reauthAccountId && (
                    <Link to={accountPath(seat.reauthAccountId)} className="underline-offset-4 hover:underline">
                      <StatusBadge status="reauth" />
                    </Link>
                  )}
                  {data.status === "current" && !holdReason(seat) && seat.enrollment && seat.enrollment !== "held" && !seat.busy && seat.workspace &&
                    <Button size="sm" variant={seat.enrollment === "connect" ? "default" : "outline"}
                      onClick={() => setTarget({
                        action: seat.enrollment === "connect" ? "connect" : "reconnect",
                        alias: seat.alias, workspace: seat.workspace!,
                        label: `${seat.accountLabel || seat.alias} · ${seat.workspaceLabel || seat.workspace}`,
                      })}>{seat.enrollment === "connect" ? "Connect" : "Reconnect"}</Button>}
                </div>
                {seat.plan && <p>{seat.plan === "self_serve_business_prolite" ? "Business Premium" : seat.plan === "team" ? "Business" : seat.plan}</p>}
                <p>{holdReason(seat) ?? (seat.enrollment === "connect" ? "Awaiting sign-in" :
                  seat.qualified === false ? `Qualification pending · ${seat.state}` : `${seat.state} · ${seat.busy}/${seat.slots} slots reserved`)}</p>
                {seat.windows.map((w, i) => (
                  <p key={i} className="text-xs text-muted-foreground">
                    {w.minutes === 10080 ? "Weekly" : w.minutes ? `${w.minutes / 60}h` : "Quota"} · {w.remaining}% left
                    {w.reset && ` · resets ${localTime(w.reset)}`}
                  </p>
                ))}
              </div>
            ))}
          </div>
          <h2 className="text-lg font-semibold">Jobs</h2>
          <div className="overflow-x-auto rounded-xl border bg-card p-4">
            <table className="w-full text-left text-xs">
              <caption className="pb-2 text-left font-semibold">Up to 500 active and recent jobs</caption>
              <thead><tr>{["Request", "Task", "Seat", "Commit", "Submitted", "Status", "Result"].map((h) =>
                <th className="p-2" key={h}>{h}</th>)}</tr></thead>
              <tbody>{data.jobs.map((job) => (
                <tr className="border-t [&>td]:p-2" key={job.id}>
                  <td>{job.thread ? <a className="underline" href={`https://chatgpt.com/local/${job.thread}`} target="_blank" rel="noreferrer">{job.id}</a> : job.id}</td>
                  <td>{job.workload === "agent-task" ? "Agent task" : job.workload === "github-runner" ? t("cloudCompute.githubRunner") : job.workload}</td><td>{job.seat ?? "Unassigned"}</td>
                  <td>{!job.revision || job.revision === "0".repeat(40) ? "—" : <span title={job.revision}>{job.revision.slice(0, 9)}</span>}</td><td>{localTime(job.created)}</td>
                  <td>{job.state === "unknown" ? "Needs reconciliation" : job.state}</td>
                  <td>{job.receipt ? `${t(job.receipt.exit || job.receipt.failed ? "cloudCompute.failed" : "cloudCompute.passed")} · ${job.receipt.seconds}s · exit ${job.receipt.exit} · ${job.receipt.tests} tests · ${job.receipt.failed} failed · ${job.receipt.skipped} skipped` : "—"}</td>
                </tr>
              ))}</tbody>
            </table>
            {!data.jobs.length && <p>No Cloud jobs recorded yet.</p>}
          </div>
        </div>
      )}
    </section>
  );
}

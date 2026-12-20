import { useQuery } from "@tanstack/react-query";
import { Cloud } from "lucide-react";
import { z } from "zod";

import { get } from "@/lib/api-client";

const snapshot = z.object({
  status: z.enum(["disabled", "unavailable", "current", "stale"]),
  checked: z.string().nullable(),
  accounts: z.array(z.object({
    alias: z.string(), workspace: z.string(), plan: z.string(), state: z.string(),
    slots: z.number(), busy: z.number(), workloads: z.array(z.string()),
    windows: z.array(z.object({
      minutes: z.number().nullable(), remaining: z.number(), reset: z.string().nullable(),
    })),
  })),
  jobs: z.array(z.object({
    id: z.string(), workload: z.string(), revision: z.string(), seat: z.string().nullable(),
    state: z.string(), thread: z.string().uuid().nullable(), created: z.string(),
    receipt: z.object({
      exit: z.number(), seconds: z.number(), tests: z.number(), skipped: z.number(), failed: z.number(),
    }).nullable(),
  })),
});

const localTime = (value: string) => new Date(value).toLocaleString();

export function CloudCompute() {
  const { data, isError } = useQuery({
    queryKey: ["dashboard", "cloud-compute"],
    queryFn: () => get("/api/dashboard/cloud-compute", snapshot),
    refetchInterval: (query) => query.state.data?.status === "disabled" ? false : 30000,
    retry: false,
  });
  if (!isError && (!data || data.status === "disabled")) return null;
  const unavailable = !data || isError || data.status === "unavailable";
  return (
    <details className="rounded-xl border bg-card p-4">
      <summary className="cursor-pointer text-sm font-semibold">
        <Cloud className="mx-2 inline size-4" aria-hidden />
        Cloud compute
        <span className="ml-3 font-normal text-muted-foreground">
          {unavailable ? "Status unavailable" : data.status === "stale" ? "Last known status" :
            `${data.jobs.filter((j) => j.state === "running").length} running · ${data.jobs.filter((j) => j.state === "queued").length} queued`}
        </span>
      </summary>
      {unavailable ? <p role="alert">Cloud dispatcher status is unavailable.</p> : (
        <div className="mt-4 space-y-4 text-sm">
          {data.checked && <p className="text-xs text-muted-foreground">Capacity checked {localTime(data.checked)}</p>}
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {data.accounts.map((seat) => (
              <div className="space-y-1 rounded-lg border p-3" key={seat.alias}>
                <strong>{seat.alias}</strong> · {seat.workspace}
                <p>{seat.plan === "self_serve_business_prolite" ? "Business Premium" : seat.plan === "team" ? "Business" : seat.plan}</p>
                <p>{seat.state} · {seat.busy}/{seat.slots} slots reserved</p>
                {seat.windows.map((w, i) => (
                  <p key={i} className="text-xs text-muted-foreground">
                    {w.minutes === 10080 ? "Weekly" : w.minutes ? `${w.minutes / 60}h` : "Quota"} · {w.remaining}% left
                    {w.reset && ` · resets ${localTime(w.reset)}`}
                  </p>
                ))}
                <p className="break-words">Eligible for {seat.workloads.join(", ") || "no workloads"}</p>
              </div>
            ))}
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <caption className="pb-2 text-left font-semibold">Workloads · up to 500 active and recent jobs</caption>
              <thead><tr>{["Request", "Workload", "Seat", "Commit", "Submitted", "Status", "Result"].map((h) =>
                <th className="p-2" key={h}>{h}</th>)}</tr></thead>
              <tbody>{data.jobs.map((job) => (
                <tr className="border-t [&>td]:p-2" key={job.id}>
                  <td>{job.thread ? <a className="underline" href={`https://chatgpt.com/local/${job.thread}`} target="_blank" rel="noreferrer">{job.id}</a> : job.id}</td>
                  <td>{job.workload}</td><td>{job.seat ?? "Unassigned"}</td>
                  <td title={job.revision}>{job.revision.slice(0, 9)}</td><td>{localTime(job.created)}</td>
                  <td>{job.state === "unknown" ? "Needs reconciliation" : job.state}</td>
                  <td>{job.receipt ? `${job.receipt.seconds}s · exit ${job.receipt.exit} · ${job.receipt.tests} tests · ${job.receipt.failed} failed · ${job.receipt.skipped} skipped` : "—"}</td>
                </tr>
              ))}</tbody>
            </table>
            {!data.jobs.length && <p>No Cloud jobs recorded yet.</p>}
          </div>
        </div>
      )}
    </details>
  );
}

import { useEffect, useRef, useState } from "react";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { usePrivacyStore } from "@/hooks/use-privacy";
import { post } from "@/lib/api-client";

const progress = z.object({
  state: z.enum(["pending", "busy", "expired", "cancelled", "registered", "failed", "unavailable"]),
  handle: z.string().optional(),
  code: z.string().optional(),
});
type Progress = z.infer<typeof progress>;
const messages = {
  registered: "Registered. The dispatcher will refresh capacity and check workload eligibility.",
  failed: "Could not verify this account. Check the Business workspace and device sign-in permission.",
  unavailable: "Enrollment is unavailable. Check the dispatcher connection before trying again.",
  expired: "This sign-in expired. Start again to get a new code.",
  cancelled: "Sign-in cancelled.",
  busy: "An enrollment is already in progress. Finish it or wait for it to expire.",
};
function send(body: object) {
  return post("/api/dashboard/cloud-compute/enrollment", progress, { body, cache: "no-store" });
}

export type Target = { action: "connect" | "reconnect"; alias: string; workspace: string; label: string };

export function CloudConnect({ target, onClose, onRegistered }: {
  target: Target; onClose: () => void; onRegistered: () => void;
}) {
  const { action, alias, workspace, label } = target;
  const [starting, setStarting] = useState(false);
  const [result, setResult] = useState<Progress>();
  const [interrupted, setInterrupted] = useState(false);
  const active = useRef(false);
  const blurred = usePrivacyStore((s) => s.blurred);
  const verb = action === "connect" ? "Connect" : "Reconnect";
  const handle = result?.handle;

  useEffect(() => {
    if (!handle) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      const next = await send({ action: "poll", handle }).catch(() => ({ state: "unavailable" } as const));
      if (stopped) return;
      setInterrupted(next.state === "unavailable");
      if (next.state === "pending" || next.state === "unavailable") {
        timer = setTimeout(poll, 2500);
      } else {
        setResult(next);
        if (next.state === "registered") onRegistered();
      }
    }
    timer = setTimeout(poll, 2500);
    return () => { stopped = true; clearTimeout(timer); };
  }, [handle, onRegistered]);

  async function start() {
    if (active.current) return;
    active.current = true;
    setStarting(true);
    const next = await send({ action, alias, workspace }).catch(() => ({ state: "unavailable" } as const));
    setResult(next);
    setStarting(false);
    active.current = false;
  }
  async function close() {
    if (starting || active.current) return;
    if (handle) {
      active.current = true;
      setStarting(true);
      const final = await send({ action: "cancel", handle }).catch(() => ({ state: "unavailable" } as const));
      active.current = false;
      setStarting(false);
      if (final.state === "unavailable" || final.state === "pending") {
        setInterrupted(true);
        return;
      }
      if (final.state !== "cancelled") {
        setResult(final);
        if (final.state === "registered") onRegistered();
        return;
      }
    }
    onClose();
  }
  return (
    <Dialog open onOpenChange={(open) => { if (!open) void close(); }}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{verb} to Cloud Compute</DialogTitle>
          <DialogDescription>
            <span className={blurred ? "privacy-blur" : undefined}>{label}</span>
          </DialogDescription>
        </DialogHeader>
        {!result ? (
          <>
            <p className="text-sm">Approve the selected Business account to let the dispatcher run Cloud jobs using its quota.
              {action === "reconnect" && " This replaces its Cloud connection after verification."}</p>
            <Button disabled={starting} onClick={start}>{starting ? "Requesting code…" : "Get sign-in code"}</Button>
          </>
        ) : result.state === "pending" ? (
          <>
            <p className="text-sm">Open OpenAI in the correct browser profile, choose the matching workspace and enter this one-time code. Keep the code private.</p>
            <code className="rounded-md bg-muted p-4 text-center text-xl tracking-widest">{result.code}</code>
            <a className="text-sm font-medium underline" href="https://auth.openai.com/codex/device" target="_blank" rel="noreferrer">Open OpenAI sign-in ↗</a>
            <p role="status" className="text-sm text-muted-foreground">{interrupted ? "Connection interrupted. Retrying the same sign-in…" : "Waiting for approval…"}</p>
          </>
        ) : <p role="status" className="text-sm">{messages[result.state]}</p>}
        <Button disabled={starting} variant="outline" onClick={close}>{handle ? "Cancel sign-in" : "Close"}</Button>
      </DialogContent>
    </Dialog>
  );
}

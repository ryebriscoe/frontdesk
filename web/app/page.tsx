"use client";

/*
 * Temporary connection check for task 1.2: shows that the web app can reach the
 * API, and the API can reach the database. Task 1.12 replaces it with the landing page.
 */

import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { getHealth, type Health } from "@/lib/api";

type State = { kind: "checking" } | Health;

const MESSAGES: Record<State["kind"], string> = {
  checking: "Checking the API and database.",
  ok: "The web app, API, and database are connected.",
  database_down: "The API is running, but it cannot reach the database.",
  api_unreachable: "We could not reach the API. Check that it is running.",
};

export default function ConnectionCheck() {
  const [state, setState] = useState<State>({ kind: "checking" });

  // Check once when the page opens. Ignore the answer if the page has closed by then.
  useEffect(() => {
    let open = true;
    void getHealth().then((health) => {
      if (open) setState(health);
    });
    return () => {
      open = false;
    };
  }, []);

  async function checkAgain() {
    setState({ kind: "checking" });
    setState(await getHealth());
  }

  return (
    <main className="mx-auto max-w-[1120px] px-4 py-8 md:px-8">
      <h1 className="text-[32px] leading-9">FrontDesk</h1>
      <p role="status" aria-live="polite" className="mt-4 max-w-[65ch]">
        {MESSAGES[state.kind]}
      </p>
      {state.kind === "database_down" && state.requestId && (
        <p className="mt-2 text-sm text-muted-foreground">
          Request ID: {state.requestId}
        </p>
      )}
      {state.kind !== "ok" && state.kind !== "checking" && (
        <Button className="mt-4" onClick={() => void checkAgain()}>
          Check again
        </Button>
      )}
    </main>
  );
}

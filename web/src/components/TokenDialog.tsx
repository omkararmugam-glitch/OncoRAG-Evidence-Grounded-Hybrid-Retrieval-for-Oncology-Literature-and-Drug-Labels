import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { KeyRound } from "lucide-react";
import { getToken, setToken } from "../api/client";
import { Button } from "./Primitives";

/**
 * Where a bearer token is entered.
 *
 * INVARIANT 3: the token is held in sessionStorage and sent as a header. It is
 * never compiled into the bundle, never written to a file in the repo, and
 * never logged. sessionStorage rather than localStorage so it does not
 * outlive the browser tab.
 *
 * With no token the console still works for query and browse when the API is
 * in open viewer mode; admin endpoints return 403 and the Operations page
 * says so.
 */
export function TokenDialog() {
  const [open, setOpen] = useState(false);
  const [value, setValue] = useState("");
  const queryClient = useQueryClient();
  const hasToken = Boolean(getToken());

  return (
    <>
      <Button
        variant="secondary"
        onClick={() => {
          setValue("");
          setOpen(true);
        }}
        title={
          hasToken
            ? "An access token is set for this tab"
            : "No access token set. Query and browse work if the API allows open viewer access."
        }
      >
        <KeyRound className="h-4 w-4" aria-hidden="true" />
        <span className="hidden sm:inline">{hasToken ? "Token set" : "Set token"}</span>
      </Button>

      {open ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="token-title"
          onKeyDown={(event) => {
            if (event.key === "Escape") setOpen(false);
          }}
        >
          <div className="w-full max-w-md rounded-lg border border-border bg-surface p-5 shadow-lg">
            <h2 id="token-title" className="font-semibold">
              Access token
            </h2>
            <p className="mt-1 text-sm text-muted">
              Stored in this browser tab only, sent as a bearer header, and
              cleared when the tab closes. An admin token also unlocks the
              Operations page.
            </p>
            <input
              type="password"
              autoFocus
              value={value}
              onChange={(event) => setValue(event.target.value)}
              placeholder="Paste token"
              aria-label="Access token"
              className="mt-3 w-full rounded-md border border-border bg-bg px-3 py-2 text-sm"
            />
            <div className="mt-4 flex justify-end gap-2">
              <Button
                variant="ghost"
                onClick={() => {
                  setToken(null);
                  queryClient.invalidateQueries();
                  setOpen(false);
                }}
              >
                Clear
              </Button>
              <Button variant="secondary" onClick={() => setOpen(false)}>
                Cancel
              </Button>
              <Button
                onClick={() => {
                  setToken(value.trim() || null);
                  // Every cached response was fetched under the old identity.
                  queryClient.invalidateQueries();
                  setOpen(false);
                }}
              >
                Save
              </Button>
            </div>
          </div>
        </div>
      ) : null}
    </>
  );
}

"use client";

import { useState } from "react";

// Temporary connection bar. Once the login page exists, the token comes from the
// auth session and this bar can be removed; the hotel picker will move to a
// proper hotel selector.
export function SetupBar({
  hotelId,
  onApply,
}: {
  hotelId: string;
  onApply: (hotelId: string, token: string) => void;
}) {
  const [hid, setHid] = useState(hotelId);
  const [token, setToken] = useState("");

  return (
    <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-3">
      <div className="mb-2 text-xs font-medium uppercase tracking-wide text-slate-500">
        Connect (development)
      </div>
      <div className="flex flex-wrap items-end gap-2">
        <label className="flex flex-col text-xs text-slate-600">
          Hotel ID
          <input
            value={hid}
            onChange={(e) => setHid(e.target.value)}
            placeholder="hotel uuid"
            className="mt-1 w-72 rounded border border-slate-300 px-2 py-1 text-sm"
          />
        </label>
        <label className="flex flex-col text-xs text-slate-600">
          Access token
          <input
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="paste bearer token"
            className="mt-1 w-72 rounded border border-slate-300 px-2 py-1 text-sm"
          />
        </label>
        <button
          onClick={() => onApply(hid.trim(), token.trim())}
          className="rounded bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-700"
        >
          Load board
        </button>
      </div>
    </div>
  );
}

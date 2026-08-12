"use client";

import { useActionState } from "react";
import { login, type LoginState } from "./actions";

const initialState: LoginState = {};

export function LoginForm() {
  const [state, formAction, pending] = useActionState(login, initialState);

  return (
    <form action={formAction} className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <label htmlFor="email" className="text-sm font-medium text-(--text-secondary)">
          E-mailadres
        </label>
        <input
          id="email"
          name="email"
          type="email"
          autoComplete="email"
          required
          className="rounded-md border border-(--border-hairline) bg-(--surface-1) px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-(--brand-primary)"
          placeholder="naam@smt.co.uk"
        />
      </div>
      <div className="flex flex-col gap-1">
        <label htmlFor="password" className="text-sm font-medium text-(--text-secondary)">
          Wachtwoord
        </label>
        <input
          id="password"
          name="password"
          type="password"
          autoComplete="current-password"
          required
          className="rounded-md border border-(--border-hairline) bg-(--surface-1) px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-(--brand-primary)"
        />
      </div>
      {state?.error && (
        <p className="text-sm text-(--status-critical)" role="alert">
          {state.error}
        </p>
      )}
      <button
        type="submit"
        disabled={pending}
        className="mt-2 rounded-md bg-(--brand-primary) px-4 py-2 text-sm font-medium text-white disabled:opacity-60"
      >
        {pending ? "Bezig met inloggen..." : "Inloggen"}
      </button>
    </form>
  );
}

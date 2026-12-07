"use client";

import { useActionState } from "react";
import { login } from "../actions";
import SubmitButton from "../SubmitButton";
import { Field, FormMessage, inputClass } from "../ui";

export default function LoginForm() {
  const [state, action] = useActionState(login, {});
  return (
    <form action={action} className="flex flex-col gap-6">
      <FormMessage message={state.error} />
      <Field label="Email" name="email">
        <input id="email" name="email" type="email" autoComplete="username" required className={inputClass} />
      </Field>
      <Field label="Password" name="password">
        <input id="password" name="password" type="password" autoComplete="current-password" required className={inputClass} />
      </Field>
      <SubmitButton pending="Signing in…">Sign in</SubmitButton>
    </form>
  );
}

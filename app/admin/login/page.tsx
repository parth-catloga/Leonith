import type { Metadata } from "next";
import Image from "next/image";
import LoginForm from "./LoginForm";
import { headingFont } from "../ui";

export const metadata: Metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <main className="flex min-h-svh items-center justify-center px-4">
      <div className="w-full max-w-sm">
        <Image src="/logos/leonith-logo-black.png" alt="Leonith" width={1600} height={566} className="mb-10 h-auto w-40" priority />
        <h1 className={`${headingFont} mb-8 text-[2rem] uppercase leading-none tracking-[-0.02em]`}>Admin sign in</h1>
        <LoginForm />
      </div>
    </main>
  );
}

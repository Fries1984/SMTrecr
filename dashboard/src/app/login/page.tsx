import { LoginForm } from "./login-form";

export default function LoginPage() {
  return (
    <div className="flex flex-1 items-center justify-center px-4">
      <div className="w-full max-w-sm rounded-xl border border-(--border-hairline) bg-(--surface-1) p-8 shadow-sm">
        <div className="mb-4 w-fit rounded-md bg-white p-2">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/smt-logo.svg" alt="SMT" width={100} height={43} />
        </div>
        <h1 className="text-lg font-semibold text-(--text-primary)">
          Recruitment Intelligence
        </h1>
        <p className="mt-1 text-sm text-(--text-secondary)">
          Log in met je SMT-account om het dashboard te bekijken.
        </p>
        <div className="mt-6">
          <LoginForm />
        </div>
      </div>
    </div>
  );
}

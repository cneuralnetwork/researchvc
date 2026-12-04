import Link from "next/link";

export default function NotFound() {
  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <div className="max-w-sm text-center">
        <p className="font-mono text-xs text-fg-subtle">404</p>
        <h1 className="mt-1 text-base font-semibold">Page not found</h1>
        <p className="mt-1 text-fg-muted">The page does not exist, or you do not have access to it.</p>
        <Link href="/projects" className="mt-4 inline-block text-accent hover:underline">
          Go to projects
        </Link>
      </div>
    </main>
  );
}

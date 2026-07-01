"use server";

const BACKEND_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

// Returns either the competition or a user-facing error. Server actions redact
// thrown error messages in production, so failures are returned, not thrown.
export async function verifyInvite(
  code: string,
  email: string,
): Promise<{ competition: string; error?: never } | { error: string }> {
  const response = await fetch(`${BACKEND_URL}/auth/verify-invite`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code, email }),
    cache: "no-store",
  });

  if (!response.ok) {
    const error = await response
      .json()
      .catch(() => ({ detail: "Invalid invite code." }));
    return { error: error.detail || "Invalid invite code." };
  }

  return (await response.json()) as { competition: string };
}

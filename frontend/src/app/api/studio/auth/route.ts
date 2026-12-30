import { NextRequest, NextResponse } from "next/server";
import {
  STUDIO_SESSION_COOKIE,
  checkStudioAdminRequest,
  isAdminSecretConfigured,
  signSessionCookieValue,
  verifyStudioAdminTokenValue,
} from "@/lib/studioAuth";

export const dynamic = "force-dynamic";

export async function GET(req: NextRequest) {
  const auth = checkStudioAdminRequest(req);
  return NextResponse.json(
    {
      auth_configured: auth.configured,
      authenticated: auth.authorized,
    },
    { headers: { "Cache-Control": "no-store" } }
  );
}

export async function POST(req: NextRequest) {
  if (!isAdminSecretConfigured()) {
    return NextResponse.json(
      { detail: "NEXUS_STUDIO_ADMIN_TOKEN (>=16 chars) is not configured on this deployment." },
      { status: 503 }
    );
  }
  const body = (await req.json().catch(() => ({}))) as { token?: unknown };
  const token = String(body.token || "");
  if (!verifyStudioAdminTokenValue(token)) {
    return NextResponse.json({ detail: "Invalid Studio Admin token." }, { status: 401 });
  }

  const secret = (process.env.NEXUS_STUDIO_ADMIN_TOKEN || "").trim();
  const expiresAtMs = Date.now() + 12 * 60 * 60 * 1000;
  const cookieVal = signSessionCookieValue(secret, expiresAtMs);
  const res = NextResponse.json(
    { authenticated: true, expires_at: new Date(expiresAtMs).toISOString() },
    { headers: { "Cache-Control": "no-store" } }
  );
  const proto = (req.headers.get("x-forwarded-proto") || req.nextUrl.protocol.replace(":", "")).toLowerCase();
  res.cookies.set({
    name: STUDIO_SESSION_COOKIE,
    value: cookieVal,
    httpOnly: true,
    sameSite: "lax",
    secure: proto === "https",
    path: "/",
    maxAge: 12 * 60 * 60,
  });
  return res;
}

export async function DELETE() {
  const res = NextResponse.json({ authenticated: false }, { headers: { "Cache-Control": "no-store" } });
  res.cookies.delete(STUDIO_SESSION_COOKIE);
  return res;
}

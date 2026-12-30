import crypto from "node:crypto";
import { NextRequest } from "next/server";

export const STUDIO_SESSION_COOKIE = "nexus_studio_session";

function getConfiguredAdminSecret(): string {
  return (process.env.NEXUS_STUDIO_ADMIN_TOKEN || "").trim();
}

function timingSafeEqualStr(a: string, b: string): boolean {
  const bufA = Buffer.from(a, "utf-8");
  const bufB = Buffer.from(b, "utf-8");
  if (bufA.length !== bufB.length) return false;
  return crypto.timingSafeEqual(bufA, bufB);
}

export function isAdminSecretConfigured(): boolean {
  return getConfiguredAdminSecret().length >= 16;
}

export function signSessionCookieValue(secret: string, expiresAtMs: number): string {
  const expStr = String(expiresAtMs);
  const sig = crypto.createHmac("sha256", secret).update(`nexus:${expStr}`, "utf-8").digest("hex");
  return `${expStr}.${sig}`;
}

export function verifySessionCookieValue(cookieVal: string, secret: string): boolean {
  const parts = cookieVal.split(".", 2);
  if (parts.length !== 2) return false;
  const [expStr, suppliedSig] = parts;
  const expMs = Number(expStr);
  if (!Number.isFinite(expMs) || expMs <= Date.now()) return false;
  const expectedSig = crypto.createHmac("sha256", secret).update(`nexus:${expStr}`, "utf-8").digest("hex");
  return timingSafeEqualStr(suppliedSig, expectedSig);
}

export function verifyStudioAdminTokenValue(candidate: string): boolean {
  const secret = getConfiguredAdminSecret();
  if (!secret || secret.length < 16 || !candidate) return false;
  return timingSafeEqualStr(candidate.trim(), secret);
}

export function checkStudioAdminRequest(req: NextRequest): {
  authorized: boolean;
  configured: boolean;
  status: number;
  detail?: string;
} {
  const secret = getConfiguredAdminSecret();
  if (!secret || secret.length < 16) {
    return {
      authorized: false,
      configured: false,
      status: 503,
      detail:
        "STUDIO_AUTH_UNCONFIGURED: Set NEXUS_STUDIO_ADMIN_TOKEN (>=16 chars) in Vercel server environment variables to protect publishing endpoints.",
    };
  }

  const hdrTok = (req.headers.get("x-nexus-admin-token") || "").trim();
  if (hdrTok && timingSafeEqualStr(hdrTok, secret)) {
    return { authorized: true, configured: true, status: 200 };
  }

  const authHdr = (req.headers.get("authorization") || "").trim();
  if (authHdr.toLowerCase().startsWith("bearer ")) {
    const bearer = authHdr.slice(7).trim();
    if (bearer && timingSafeEqualStr(bearer, secret)) {
      return { authorized: true, configured: true, status: 200 };
    }
  }

  const cookieVal = req.cookies.get(STUDIO_SESSION_COOKIE)?.value || "";
  if (cookieVal && verifySessionCookieValue(cookieVal, secret)) {
    return { authorized: true, configured: true, status: 200 };
  }

  return {
    authorized: false,
    configured: true,
    status: 401,
    detail: "UNAUTHORIZED: Unlock Studio Admin session (NEXUS_STUDIO_ADMIN_TOKEN) before using publishing endpoints.",
  };
}

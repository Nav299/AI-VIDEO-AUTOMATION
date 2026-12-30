import crypto from "node:crypto";
import { NextRequest, NextResponse } from "next/server";
import { STUDIO_FIVE_CHANNELS } from "@/lib/youtubeChannels";

export const dynamic = "force-dynamic";

function b64UrlDecode(segment: string): Buffer {
  const normalized = segment.replace(/-/g, "+").replace(/_/g, "/");
  const pad = "=".repeat((4 - (normalized.length % 4)) % 4);
  return Buffer.from(normalized + pad, "base64");
}

function resolveCandidateAppSecrets(): string[] {
  const secrets = new Set<string>();
  const globalSecret = (process.env.META_APP_SECRET || "").trim();
  if (globalSecret) secrets.add(globalSecret);
  for (const ch of STUDIO_FIVE_CHANNELS) {
    const metaPrefix = ch.credential_env_prefix.replace(/^YT_/, "META_");
    const val = (process.env[`${metaPrefix}_APP_SECRET`] || "").trim();
    if (val) secrets.add(val);
  }
  return Array.from(secrets);
}

export async function POST(req: NextRequest) {
  try {
    const contentType = (req.headers.get("content-type") || "").toLowerCase();
    const rawBody = await req.text();
    let signedRequest = "";

    if (contentType.includes("application/json")) {
      const parsed = JSON.parse(rawBody || "{}") as { signed_request?: unknown };
      signedRequest = String(parsed.signed_request || "");
    } else {
      const params = new URLSearchParams(rawBody);
      signedRequest = String(params.get("signed_request") || "");
    }

    const parts = signedRequest.split(".", 2);
    if (parts.length !== 2 || !parts[0] || !parts[1]) {
      return NextResponse.json({ detail: "Invalid Meta signed_request format." }, { status: 400 });
    }
    const [encSig, encPayload] = parts;
    const suppliedSig = b64UrlDecode(encSig);
    const payloadJson = JSON.parse(b64UrlDecode(encPayload).toString("utf-8")) as {
      user_id?: string | number;
    };

    const secrets = resolveCandidateAppSecrets();
    if (secrets.length === 0) {
      return NextResponse.json(
        { detail: "Meta App Secret not configured to verify signed_request signature." },
        { status: 400 }
      );
    }

    const verified = secrets.some((secret) => {
      const expectedSig = crypto.createHmac("sha256", secret).update(encPayload, "ascii").digest();
      return (
        expectedSig.length === suppliedSig.length &&
        crypto.timingSafeEqual(expectedSig, suppliedSig)
      );
    });
    if (!verified) {
      return NextResponse.json({ detail: "Invalid signed_request HMAC signature." }, { status: 400 });
    }

    const confirmationCode = `nexus_del_${crypto.randomBytes(8).toString("hex")}`;
    const origin = req.nextUrl.origin;
    const userIdStr = String(payloadJson.user_id || "").trim();
    const userHash = userIdStr
      ? crypto.createHash("sha256").update(userIdStr, "utf-8").digest("hex").slice(0, 16)
      : "anonymous";

    return NextResponse.json(
      {
        url: `${origin}/api/meta/deletion-status?code=${encodeURIComponent(confirmationCode)}&ref=${encodeURIComponent(userHash)}`,
        confirmation_code: confirmationCode,
      },
      { headers: { "Cache-Control": "no-store" } }
    );
  } catch (err) {
    return NextResponse.json(
      { detail: err instanceof Error ? err.message : "Failed to process Meta data deletion request." },
      { status: 400 }
    );
  }
}

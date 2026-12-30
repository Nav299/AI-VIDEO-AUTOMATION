import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";

export async function GET(req: NextRequest) {
  const code = String(req.nextUrl.searchParams.get("code") || "").trim();
  if (!code || !code.startsWith("nexus_del_")) {
    return NextResponse.json({ detail: "Valid deletion confirmation code is required." }, { status: 404 });
  }
  const ref = String(req.nextUrl.searchParams.get("ref") || "").trim() || "verified";
  return NextResponse.json(
    {
      confirmation_code: code,
      user_ref: ref,
      status: "deleted",
      note: "Vercel standalone mode stores no persistent Meta user tokens; any local DPAPI vault tokens must be purged on the studio host.",
    },
    { headers: { "Cache-Control": "no-store" } }
  );
}

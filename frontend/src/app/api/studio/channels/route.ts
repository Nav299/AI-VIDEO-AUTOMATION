import { NextResponse } from "next/server";
import { getStudioChannelsSafeStatus, isAutoPublishEnabledServer } from "@/lib/youtubeChannels";

export const dynamic = "force-dynamic";

export async function GET() {
  return NextResponse.json({
    mode: "vercel_standalone",
    budget_inr: 0,
    global_auto_publish_enabled: isAutoPublishEnabledServer(),
    channels: getStudioChannelsSafeStatus(),
  });
}

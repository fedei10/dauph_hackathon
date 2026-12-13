import { NextRequest, NextResponse } from "next/server";
import { emitClientEvent } from "@/lib/telemetry-node";

/** Browser errors, unhandled rejections and failed API calls -> Loki via OTLP. */
export async function POST(request: NextRequest) {
  const payload = (await request.json().catch(() => null)) as Record<string, unknown> | null;
  if (payload && typeof payload === "object") {
    const traceparent = typeof payload.traceparent === "string" ? payload.traceparent : request.headers.get("traceparent");
    await emitClientEvent(payload, traceparent);
  }
  return new NextResponse(null, { status: 204 });
}

"use client";

import { useEffect } from "react";
import { installErrorReporting } from "@/lib/telemetry-client";

export function TelemetryReporter() {
  useEffect(() => {
    installErrorReporting();
  }, []);
  return null;
}

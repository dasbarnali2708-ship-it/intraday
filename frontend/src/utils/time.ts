import { TickMarkType, type Time } from "lightweight-charts";

export const IST_TIMEZONE = "Asia/Kolkata";

const timeFmt = new Intl.DateTimeFormat("en-IN", {
  timeZone: IST_TIMEZONE,
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hour12: false,
});

const shortTimeFmt = new Intl.DateTimeFormat("en-IN", {
  timeZone: IST_TIMEZONE,
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

const dateFmt = new Intl.DateTimeFormat("en-IN", {
  timeZone: IST_TIMEZONE,
  day: "2-digit",
  month: "short",
});

const dateTimeFmt = new Intl.DateTimeFormat("en-IN", {
  timeZone: IST_TIMEZONE,
  day: "2-digit",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

const monthFmt = new Intl.DateTimeFormat("en-IN", {
  timeZone: IST_TIMEZONE,
  month: "short",
  year: "2-digit",
});

const yearFmt = new Intl.DateTimeFormat("en-IN", {
  timeZone: IST_TIMEZONE,
  year: "numeric",
});

function toDate(input: string | number | Date | null | undefined): Date | null {
  if (input === null || input === undefined) return null;
  if (input instanceof Date) return Number.isNaN(input.getTime()) ? null : input;
  if (typeof input === "number") {
    // Handle both epoch seconds (< 1e12) and epoch ms
    const ms = input < 1e12 ? input * 1000 : input;
    const d = new Date(ms);
    return Number.isNaN(d.getTime()) ? null : d;
  }
  const d = new Date(input);
  return Number.isNaN(d.getTime()) ? null : d;
}

export function formatIstTime(input: string | number | Date | null | undefined, withSuffix = true): string {
  const d = toDate(input);
  if (!d) return "No timestamp";
  const t = timeFmt.format(d);
  return withSuffix ? `${t} IST` : t;
}

export function formatIstDateTime(input: string | number | Date | null | undefined, withSuffix = true): string {
  const d = toDate(input);
  if (!d) return "No timestamp";
  const dt = dateTimeFmt.format(d);
  return withSuffix ? `${dt} IST` : dt;
}

export function formatChartTickIst(time: Time, tickMarkType: TickMarkType): string | null {
  if (typeof time !== "number") return null;
  const d = new Date(time * 1000);
  if (Number.isNaN(d.getTime())) return null;

  switch (tickMarkType) {
    case TickMarkType.Year:
      return yearFmt.format(d);
    case TickMarkType.Month:
      return monthFmt.format(d);
    case TickMarkType.DayOfMonth:
      return dateFmt.format(d);
    case TickMarkType.TimeWithSeconds:
      return timeFmt.format(d);
    case TickMarkType.Time:
    default:
      return shortTimeFmt.format(d);
  }
}

export function formatCrosshairIst(time: Time): string {
  if (typeof time !== "number") return String(time);
  return formatIstDateTime(time, true);
}

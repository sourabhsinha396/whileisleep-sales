const time = (at: Date) =>
  at.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });

const midnight = (at: Date) =>
  new Date(at.getFullYear(), at.getMonth(), at.getDate()).getTime();

/** A coming day in words, such as "tomorrow" or "Thu 14 Jan". */
export function dayName(at: string, now = new Date()) {
  const day = new Date(at);
  const away = Math.round((midnight(day) - midnight(now)) / 86_400_000);
  if (away === 0) return "today";
  if (away === 1) return "tomorrow";
  return day.toLocaleDateString(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
}

/** Such as "tomorrow at 10:42". */
export const whenOf = (at: string, now = new Date()) =>
  `${dayName(at, now)} at ${time(new Date(at))}`;

export const timeOf = (at: string) => time(new Date(at));

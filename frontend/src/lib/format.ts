export function formatTeamName(teamId: string): string {
  return teamId
    .replace(/^team_/, "")
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export function formatSourceName(source: string): string {
  switch (source.toLowerCase()) {
    case "cicd":
      return "CI/CD";
    case "github":
      return "GitHub";
    case "slack":
      return "Slack";
    case "jira":
      return "Jira";
    case "ide":
      return "IDE";
    default:
      return source;
  }
}

export function formatEventType(eventType: string): string {
  return eventType
    .replace(/_/g, " ")
    .replace(/\bcicd\b/gi, "CI/CD")
    .replace(/\bpr\b/gi, "PR")
    .replace(/\bide\b/gi, "IDE")
    .replace(/\bdm\b/gi, "DM")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function formatShortDate(isoDate: string): string {
  const parsed = new Date(`${isoDate}T00:00:00Z`);
  return parsed.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
}

export function formatUtcTime(isoTimestamp: string): string {
  const parsed = new Date(isoTimestamp);
  return parsed.toLocaleTimeString("en-US", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: "UTC",
  });
}

export function formatUtcDateTime(isoTimestamp: string): string {
  const parsed = new Date(isoTimestamp);
  return (
    parsed.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      timeZone: "UTC",
    }) +
    " " +
    formatUtcTime(isoTimestamp) +
    " UTC"
  );
}

export function formatMinutes(value: number | null): string {
  if (value === null || Number.isNaN(value)) {
    return "No return";
  }
  return `${value.toFixed(1)} min`;
}

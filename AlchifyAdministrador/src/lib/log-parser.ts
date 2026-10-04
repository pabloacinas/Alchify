export type ParsedTurn = {
  role: 'client' | 'assistant' | 'system';
  text: string;
  timestamp: string | null;
};

const CLIENT_PATTERNS = [
  /^(?:Cliente|Usuario|Client|User|Caller|Llamante)\s*[:]\s*(.*)$/im,
  /^\[Cliente\]\s*(.*)$/im,
  /^(?:Cliente|Client)\s*[:]\s*(.*)/im,
];

const ASSISTANT_PATTERNS = [
  /^(?:Alchi|Assistant|Asistente|AI|Bot|Agente)\s*[:]\s*(.*)$/im,
  /^\[Alchi\]\s*(.*)$/im,
  /^(?:Alchi|Assistant|Asistente)\s*[:]\s*(.*)/im,
];

const SYSTEM_PATTERNS = [
  /^(?:System|Sistema|Info|DEBUG|INFO)\s*[:]\s*(.*)$/im,
  /^\[(?:SYSTEM|INFO|DEBUG)\]\s*(.*)$/im,
];

const TIMESTAMP_PATTERNS = [
  /^\[(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2}))\]/,
  /^\[(\d{2}:\d{2}:\d{2})\]/,
  /^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})/,
  /^\[(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})\]/,
  /^(\d{2}:\d{2}:\d{2})/,
];

export function parseConversation(rawLog: string): ParsedTurn[] {
  if (!rawLog) return [];
  const lines = rawLog.split('\n');
  const turns: ParsedTurn[] = [];

  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed) continue;

    let timestamp: string | null = null;
    let content = trimmed;
    for (const pattern of TIMESTAMP_PATTERNS) {
      const match = content.match(pattern);
      if (match) {
        timestamp = match[1];
        content = trimmed.slice(match[0].length).trim();
        break;
      }
    }

    let role: 'client' | 'assistant' | 'system' | null = null;
    let text = content;

    for (const pattern of CLIENT_PATTERNS) {
      const match = content.match(pattern);
      if (match) {
        role = 'client';
        text = match[1].trim();
        break;
      }
    }

    if (!role) {
      for (const pattern of ASSISTANT_PATTERNS) {
        const match = content.match(pattern);
        if (match) {
          role = 'assistant';
          text = match[1].trim();
          break;
        }
      }
    }

    if (!role) {
      for (const pattern of SYSTEM_PATTERNS) {
        const match = content.match(pattern);
        if (match) {
          role = 'system';
          text = match[1].trim();
          break;
        }
      }
    }

    if (role === null) {
      role = 'system';
    }

    turns.push({ role, text, timestamp });
  }

  return turns;
}

/**
 * A `tool_call` event of the analysis reads `<tool> <what it does>`. A command without a
 * description reads `Bash $ <command>`. Older runs wrote `<tool> <its input as JSON>`, cut at 300
 * characters, so that form is read too, also when it is cut.
 */
export type ToolCall = {
  tool: string;
  /** What the call does, in words. */
  words?: string;
  /** The name of the file it wrote, read or changed. */
  file?: string;
  /** The command, or the raw input when it cannot be read. */
  raw?: string;
};

export function readToolCall(text: string): ToolCall {
  const space = text.indexOf(' ');
  const tool = space === -1 ? text : text.slice(0, space);
  const what = space === -1 ? '' : text.slice(space + 1).trim();
  if (what.startsWith('{')) return fromJson(tool, what);
  if (what.startsWith('$ ')) return { tool, raw: what.slice(2) };
  if (what === '') return { tool };
  if (tool === 'Write' || tool === 'Edit' || tool === 'Read') return { tool, file: baseName(what) };
  return { tool, words: what };
}

function fromJson(tool: string, json: string): ToolCall {
  const path = jsonString(json, 'file_path');
  return {
    tool,
    words: jsonString(json, 'description'),
    file: path === undefined ? undefined : baseName(path),
    raw: jsonString(json, 'command') ?? json,
  };
}

/** The string `key` of a JSON object, also when the text is cut after that string ends. */
function jsonString(json: string, key: string): string | undefined {
  const whole = parsed(json);
  if (whole !== undefined) {
    const value = whole[key];
    return typeof value === 'string' && value !== '' ? value : undefined;
  }
  const match = new RegExp(`"${key}":\\s*("(?:[^"\\\\]|\\\\.)*")`).exec(json);
  const value = match?.[1] === undefined ? undefined : safeParse(match[1]);
  return typeof value === 'string' && value !== '' ? value : undefined;
}

function parsed(json: string): Record<string, unknown> | undefined {
  const value = safeParse(json);
  return typeof value === 'object' && value !== null
    ? (value as Record<string, unknown>)
    : undefined;
}

function safeParse(json: string): unknown {
  try {
    return JSON.parse(json) as unknown;
  } catch {
    return undefined;
  }
}

function baseName(path: string): string {
  return path.split('/').at(-1) ?? path;
}

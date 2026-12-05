/**
 * Plain language: Read the server's progressive reply as a series of small JSON
 * messages, even when a network chunk splits a message or a Unicode character.
 *
 * Technical role: Decode UTF-8 bytes into newline-delimited JSON (NDJSON), enforce
 * the frame-size limit, and await each callback in order. Cancel the reader on a
 * parsing or callback failure and always release its lock. The API client checks
 * each message's protocol fields; this reader only decodes the JSON values.
 */
export const MAX_NDJSON_FRAME_CHARACTERS = 2_000_000;

// Question trail, step 31 of 34 transport helper: decode byte chunks into JSON messages.
// streamAnswer's callback in frontend/src/api/client.ts checks their meaning and order.
export async function readNdjson(
  stream: ReadableStream<Uint8Array>,
  onValue: (value: unknown) => void | Promise<void>
) {
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  const parseLine = async (line: string) => {
    if (line.length > MAX_NDJSON_FRAME_CHARACTERS) {
      throw new Error("Archivist received an oversized progressive response frame.");
    }
    const normalized = line.trim();
    if (!normalized) return;
    let value: unknown;
    try {
      value = JSON.parse(normalized);
    } catch {
      throw new Error("Archivist received a malformed progressive response frame.");
    }
    await onValue(value);
  };

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      if (buffer.length > MAX_NDJSON_FRAME_CHARACTERS && !buffer.includes("\n")) {
        throw new Error("Archivist received an oversized progressive response frame.");
      }
      let newline = buffer.indexOf("\n");
      while (newline >= 0) {
        await parseLine(buffer.slice(0, newline).replace(/\r$/, ""));
        buffer = buffer.slice(newline + 1);
        newline = buffer.indexOf("\n");
      }
      if (buffer.length > MAX_NDJSON_FRAME_CHARACTERS) {
        throw new Error("Archivist received an oversized progressive response frame.");
      }
    }
    buffer += decoder.decode();
    await parseLine(buffer.replace(/\r$/, ""));
  } catch (error) {
    // Stop consuming the HTTP body when the protocol is already unusable.
    // This signals a disconnect promptly so the server can close its stream
    // half and eventually release the public concurrency lease. The paid
    // provider worker intentionally continues server-side for accounting.
    try {
      await reader.cancel(error);
    } catch {
      // Preserve the original parser/callback failure.
    }
    throw error;
  } finally {
    reader.releaseLock();
  }
}

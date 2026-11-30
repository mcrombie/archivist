/**
 * Plain language: Turn a caught error into a short message that the interface can display.
 *
 * Technical role: Return Error.message when available, otherwise the existing generic fallback.
 * This helper does not classify errors or retry requests.
 */



export function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong.";
}

// Where the API is, read at run time so one image serves every machine. In Docker
// Compose it is http://api:8000; on a laptop, the API's own port.
export function apiUrl(): string {
  return (process.env.API_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
}

/** Mock health endpoint, matching the FastAPI backend's /api/health shape. Shadowed when API_URL is set. */
export function GET() {
  return Response.json({ ok: true, mock: true, models: ["local", "cloud"], chunks: 0, embeddings: false, local_available: false });
}

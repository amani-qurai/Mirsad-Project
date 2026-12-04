import { forward } from "../../../src/api/proxy";

type Context = { params: Promise<{ path: string[] }> };

export const dynamic = "force-dynamic";

async function handle(request: Request, { params }: Context): Promise<Response> {
  return forward(request, (await params).path);
}

export { handle as GET, handle as POST, handle as PUT, handle as PATCH, handle as DELETE };

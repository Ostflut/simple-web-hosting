import { createHmac, timingSafeEqual } from 'node:crypto';
export const dynamic = 'force-dynamic';
export function session() { return createHmac('sha256', process.env.SESSION_SECRET).update('test-session').digest('hex') }
export async function POST(request) {
 const value = String((await request.formData()).get('password') || '');
 const a = Buffer.from(value), b = Buffer.from(process.env.TEST_PASSWORD || '');
 if (!a.length || a.length !== b.length || !timingSafeEqual(a,b)) return new Response('Forbidden', {status:403});
 return new Response(null, {status:303, headers:{Location:'/dashboard','Set-Cookie':`session=${session()}; Path=/; HttpOnly; SameSite=Strict`}});
}

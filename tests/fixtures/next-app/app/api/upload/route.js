import { cookies } from 'next/headers';
import { writeFile } from 'node:fs/promises';
import path from 'node:path';
import { session } from '../login/route';
export async function POST(req) {
 if ((await cookies()).get('session')?.value !== session()) return new Response('Forbidden',{status:403});
 const file = (await req.formData()).get('file');
 if (!(file instanceof File) || file.size > 1048576) return new Response('Invalid file',{status:400});
 await writeFile(path.join(process.env.DATA_DIR, 'upload.bin'), Buffer.from(await file.arrayBuffer()));
 return new Response('saved');
}

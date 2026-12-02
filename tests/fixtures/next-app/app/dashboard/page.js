import { cookies } from 'next/headers';
import { redirect } from 'next/navigation';
import { DatabaseSync } from 'node:sqlite';
import path from 'node:path';
import { session } from '../api/login/route';
export const dynamic = 'force-dynamic';
export default async function Dashboard() {
 if ((await cookies()).get('session')?.value !== session()) redirect('/');
 const db = new DatabaseSync(path.join(process.env.DATA_DIR, 'visits.sqlite'));
 db.exec('CREATE TABLE IF NOT EXISTS visits (id INTEGER PRIMARY KEY); INSERT INTO visits DEFAULT VALUES');
 const n = db.prepare('SELECT count(*) AS n FROM visits').get().n; db.close();
 return <main><h1>Dashboard</h1><p>Besuche: {n}</p><form action="/api/upload" method="post" encType="multipart/form-data"><input type="file" name="file" required/><button>Hochladen</button></form></main>;
}
